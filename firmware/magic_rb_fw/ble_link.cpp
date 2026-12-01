#include "ble_link.h"
#include "config.h"
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLESecurity.h>
#if defined(CONFIG_BLUEDROID_ENABLED)
#include <BLE2902.h>
#endif
#if !defined(CONFIG_NIMBLE_ENABLED)
#error "需要 NimBLE 协议栈：特征加密权限与写入加密检查依赖 NimBLE（DR-02）"
#endif
#include <Preferences.h>
#include <esp_random.h>
#include <esp_mac.h>

// GATT UUID（magic_RB 自定义服务）
#define SVC_UUID  "7f4a0001-3c2e-4b8a-9d1e-6d616769635f"
#define CMD_UUID  "7f4a0002-3c2e-4b8a-9d1e-6d616769635f"   // APP → 棒：JSON 命令（write）
#define EVT_UUID  "7f4a0003-3c2e-4b8a-9d1e-6d616769635f"   // 棒 → APP：JSON 事件（notify）
#define DATA_UUID "7f4a0004-3c2e-4b8a-9d1e-6d616769635f"   // 棒 → APP：原始数据流（notify，二进制）

#define PAIR_ADV_MS      60000   // KEY-07：配对广播 60 s
#define PAIR_CONFIRM_MS  30000   // KEY-08：手机连上后 30 s 内短按确认
#define AUTH_TIMEOUT_MS  5000    // 非配对模式：连上后 5 s 内必须出示令牌

static BLEServer *s_srv = nullptr;
static BLECharacteristic *s_cmd = nullptr, *s_evt = nullptr, *s_data = nullptr;
static Preferences s_prefs;
static String s_token;
static volatile bool s_connected = false, s_connEdge = false, s_discEdge = false;
static volatile bool s_encrypted = false;     // 本次连接已加密（收到过加密链路上的写入）（DR-02）
static bool s_authed = false, s_pairing = false, s_awaitConfirm = false, s_stream = false;
static uint32_t s_pairStart = 0, s_connMs = 0, s_confirmStart = 0;
static void (*s_cb)(const String &, const String &) = nullptr;

// 收到的命令放进环形队列，在 loop 里处理（BLE 回调线程里不做重活）
static String s_q[8];
static volatile uint8_t s_qh = 0, s_qt = 0;
static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;

// 原始数据打包：每包最多 6 个采样
struct __attribute__((packed)) RawRec { uint16_t seq; uint32_t t; int16_t ax, ay, az, gx, gy, gz; };
static uint8_t s_pkt[2 + 6 * sizeof(RawRec)];
static uint8_t s_pktN = 0;

class SrvCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { s_connected = true; s_encrypted = false; s_connEdge = true; }
  void onDisconnect(BLEServer *) override {
    s_connected = false; s_encrypted = false; s_discEdge = true;
    BLESecurity::resetSecurity();               // 库在断开时不复位"已发起加密"标志，不复位则只有开机后第一次连接会发起加密
  }
};
class CmdCb : public BLECharacteristicCallbacks {
  // NimBLE：带连接描述的重载，可以看到本次写入所在链路是否已加密
  void onWrite(BLECharacteristic *c, ble_gap_conn_desc *desc) override {
    if (!desc || !desc->sec_state.encrypted) return;   // 未加密链路不可写配置（F-50）；正常情况下协议栈已按 WRITE_ENC 拒绝
    s_encrypted = true;
    String v = c->getValue();
    portENTER_CRITICAL(&s_mux);
    uint8_t n = (s_qh + 1) % 8;
    if (n != s_qt) { s_q[s_qh] = v; s_qh = n; }
    portEXIT_CRITICAL(&s_mux);
  }
};

static void notifyEvt(const String &s) {
  if (!s_connected || !s_evt) return;
  s_evt->setValue((uint8_t *)s.c_str(), s.length());
  s_evt->notify();
}

static void advertise() {
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(SVC_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

static String newToken() {
  char b[33];
  for (int i = 0; i < 16; i++) sprintf(b + i * 2, "%02x", (unsigned)(esp_random() & 0xFF));
  return String(b);
}

static void dropConnection() {
  if (s_srv && s_connected) s_srv->disconnect(s_srv->getConnId());
}

namespace ble {

String jsonGet(const String &j, const char *key) {
  String k = String("\"") + key + "\"";
  int i = j.indexOf(k);
  if (i < 0) return "";
  i = j.indexOf(':', i + k.length());
  if (i < 0) return "";
  i++;
  while (i < (int)j.length() && j[i] == ' ') i++;
  if (i < (int)j.length() && j[i] == '"') {
    int e = j.indexOf('"', i + 1);
    return e < 0 ? "" : j.substring(i + 1, e);
  }
  int e = i;
  while (e < (int)j.length() && j[e] != ',' && j[e] != '}' && j[e] != ' ') e++;
  return j.substring(i, e);
}

void begin() {
  s_prefs.begin("ble", false);
  s_token = s_prefs.getString("token", "");
  // 设备名带 MAC 后 4 位，便于 APP 列表区分多台（FR-003）
  uint8_t mac[6]; esp_read_mac(mac, ESP_MAC_BT);
  char name[24]; snprintf(name, sizeof(name), "%s-%02X%02X", DEVICE_NAME, mac[4], mac[5]);
  BLEDevice::init(name);
  BLEDevice::setMTU(247);
  BLESecurity::setAuthenticationMode(true, false, true);      // 绑定 + LE 安全连接加密（FR-006）
  BLESecurity::setForceAuthentication(true);                  // 每次连接由魔法棒主动发起加密（DR-02）
  s_srv = BLEDevice::createServer();
  s_srv->setCallbacks(new SrvCb());
  BLEService *svc = s_srv->createService(SVC_UUID);
  // *_ENC 只在 NimBLE 下生效（Bluedroid 下为 0），本工程为 NimBLE；CmdCb 另有加密检查兜底（DR-02）
  s_cmd = svc->createCharacteristic(CMD_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR | BLECharacteristic::PROPERTY_WRITE_ENC);
  s_cmd->setCallbacks(new CmdCb());
  s_evt = svc->createCharacteristic(EVT_UUID, BLECharacteristic::PROPERTY_NOTIFY | BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_READ_ENC);
  s_data = svc->createCharacteristic(DATA_UUID, BLECharacteristic::PROPERTY_NOTIFY);
#if defined(CONFIG_BLUEDROID_ENABLED)
  s_evt->addDescriptor(new BLE2902());
  s_data->addDescriptor(new BLE2902());
#endif
  svc->start();
  advertise();                                                 // 醒着就广播，已配对的手机可自动重连
  Serial.printf("[ble] %s, paired=%d\n", name, paired());
}

void poll() {
  uint32_t now = millis();
  if (s_connEdge) {
    s_connEdge = false; s_connMs = now; s_authed = false; s_stream = false;
    if (s_pairing) {
      s_awaitConfirm = true; s_confirmStart = now;
      notifyEvt("{\"ev\":\"pair_req\",\"timeout\":30}");      // APP 显示"请在 30 s 内按一下魔法棒"（A-04）
    }
    Serial.println("[ble] connected");
  }
  if (s_discEdge) {
    s_discEdge = false; s_authed = false; s_stream = false; s_awaitConfirm = false;
    Serial.println("[ble] disconnected");
    advertise();
  }
  // 配对广播超时
  if (s_pairing && !s_connected && now - s_pairStart > PAIR_ADV_MS) { s_pairing = false; Serial.println("[ble] pairing timeout"); }
  // 等待按键确认超时
  if (s_awaitConfirm && now - s_confirmStart > PAIR_CONFIRM_MS) {
    s_awaitConfirm = false; s_pairing = false;
    notifyEvt("{\"ev\":\"pair_timeout\"}");
    delay(50); dropConnection();
  }
  // 非配对连接未及时认证：断开
  if (s_connected && !s_authed && !s_pairing && now - s_connMs > AUTH_TIMEOUT_MS) {
    notifyEvt("{\"ev\":\"auth_fail\",\"reason\":\"timeout\"}");
    delay(50); dropConnection();
  }
  // 处理命令
  while (s_qt != s_qh) {
    String j;
    portENTER_CRITICAL(&s_mux); j = s_q[s_qt]; s_qt = (s_qt + 1) % 8; portEXIT_CRITICAL(&s_mux);
    String op = jsonGet(j, "op");
    // APP 订阅通知后主动查询配对状态：连接时发的 pair_req 可能早于订阅而丢失（DR-04）
    if (op == "pair_status") {
      if (s_awaitConfirm) {
        uint32_t left = (PAIR_CONFIRM_MS - (now - s_confirmStart) + 999) / 1000;
        notifyEvt(String("{\"ev\":\"pair_req\",\"timeout\":") + left + "}");
      } else {
        notifyEvt(String("{\"ev\":\"pair_idle\",\"paired\":") + (paired() ? 1 : 0) + "}");
      }
      continue;
    }
    if (op == "auth") {
      if (s_token.length() && jsonGet(j, "token") == s_token) { s_authed = true; notifyEvt("{\"ev\":\"auth_ok\"}"); }
      else { notifyEvt("{\"ev\":\"auth_fail\",\"reason\":\"token\"}"); delay(50); dropConnection(); }
      continue;
    }
    if (!s_authed) { notifyEvt("{\"ev\":\"err\",\"code\":\"E_AUTH\"}"); continue; }   // 未认证不得写配置（FR-006）
    if (op == "stream") { s_stream = jsonGet(j, "on") == "1"; s_pktN = 0; }
    if (s_cb) s_cb(op, j);
  }
}

bool connected() { return s_connected; }
bool authed() { return s_connected && s_authed; }
bool paired() { return s_token.length() > 0; }
bool pairing() { return s_pairing; }
bool awaitingConfirm() { return s_awaitConfirm; }

void enterPairing() {
  s_pairing = true; s_pairStart = millis(); s_awaitConfirm = false;
  if (s_connected) dropConnection();                           // 换手机：断开当前连接
  advertise();
  Serial.println("[ble] pairing mode (60 s)");
}

void confirmPairing() {
  if (!s_awaitConfirm) return;
  if (!s_encrypted) {                                          // 令牌只在加密链路上下发（DR-02）
    notifyEvt("{\"ev\":\"err\",\"code\":\"E_ENC\"}");
    Serial.println("[ble] confirm ignored: link not encrypted");
    return;
  }
  s_token = newToken();
  s_prefs.putString("token", s_token);
  s_awaitConfirm = false; s_pairing = false; s_authed = true;
  notifyEvt(String("{\"ev\":\"paired\",\"token\":\"") + s_token + "\"}");
  Serial.println("[ble] paired");
}

void clearPairing() {
  s_token = ""; s_prefs.remove("token");
  s_authed = false; s_pairing = false; s_awaitConfirm = false;
  dropConnection();
  Serial.println("[ble] pairing cleared");
}

void sendEvent(const String &json) { if (authed()) notifyEvt(json); }

void sendRaw(const ImuSample &s) {
  if (!s_stream || !authed() || !s_data) return;
  RawRec r;
  r.seq = s.seq; r.t = s.t_ms;
  r.ax = (int16_t)(s.ax * 1000); r.ay = (int16_t)(s.ay * 1000); r.az = (int16_t)(s.az * 1000);   // mg
  r.gx = (int16_t)(s.gx * 10);   r.gy = (int16_t)(s.gy * 10);   r.gz = (int16_t)(s.gz * 10);     // 0.1 °/s
  uint16_t mtu = s_srv->getPeerMTU(s_srv->getConnId());
  uint8_t perPkt = mtu > 3 + 2 ? (mtu - 3 - 2) / sizeof(RawRec) : 1;
  if (perPkt > 6) perPkt = 6;
  if (perPkt < 1) perPkt = 1;
  memcpy(s_pkt + 2 + s_pktN * sizeof(RawRec), &r, sizeof(r));
  if (++s_pktN >= perPkt) {
    s_pkt[0] = 1; s_pkt[1] = s_pktN;                           // 类型 1 = 6 轴原始数据
    s_data->setValue(s_pkt, 2 + s_pktN * sizeof(RawRec));
    s_data->notify();
    s_pktN = 0;
  }
}

void sendData(const uint8_t *d, size_t n) {
  if (!authed() || !s_data) return;
  s_data->setValue((uint8_t *)d, n);
  s_data->notify();
}

bool streamOn() { return s_stream && authed(); }
void stop() { if (s_connected) dropConnection(); BLEDevice::deinit(false); }
void onCommand(void (*cb)(const String &, const String &)) { s_cb = cb; }

}  // namespace ble
