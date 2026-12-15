#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>

// TFT pins
#define TFT_CS   15
#define TFT_DC   19
#define TFT_RST  -1
#define TFT_MOSI 23
#define TFT_SCK  18

Adafruit_ST7735 tft = Adafruit_ST7735(TFT_CS, TFT_DC, TFT_RST);

const char* ssid = "ARC-BETA";
const char* password = "n4n0@82bb";
const char* bridgeUrl = "https://my-esp32-bridge.loca.lt/latest-message";

// Chat Log Buffer Configuration (for 128x160 portrait screen at text size 1)
const int MAX_LINES = 15;      // Number of lines that fit vertically (15 * 10px = 150px)
const int CHARS_PER_LINE = 20; // Max characters per line on 128px width
String chatLines[MAX_LINES];
int lineCount = 0;

String lastMessageFingerprint = "";

void redrawScreen() {
  tft.fillScreen(ST7735_BLACK);
  tft.setTextSize(1);
  tft.setTextWrap(false);

  for (int i = 0; i < lineCount; i++) {
    int yPos = 4 + (i * 10); // 10 pixels vertical spacing per line
    tft.setCursor(4, yPos);

    // Highlight sender name before " ; " in cyan, message in white
    int sepIndex = chatLines[i].indexOf(" ; ");
    if (sepIndex != -1) {
      tft.setTextColor(ST7735_CYAN);
      tft.print(chatLines[i].substring(0, sepIndex));
      tft.setTextColor(ST7735_YELLOW);
      tft.print(" ; ");
      tft.setTextColor(ST7735_WHITE);
      tft.print(chatLines[i].substring(sepIndex + 3));
    } else {
      // Continuation line of a wrapped long message
      tft.setTextColor(ST7735_WHITE);
      tft.print(chatLines[i]);
    }
  }
}

void pushLine(String line) {
  if (lineCount < MAX_LINES) {
    chatLines[lineCount] = line;
    lineCount++;
  } else {
    // Screen is full: shift all lines up by 1 (oldest disappears) and add new at bottom
    for (int i = 0; i < MAX_LINES - 1; i++) {
      chatLines[i] = chatLines[i + 1];
    }
    chatLines[MAX_LINES - 1] = line;
  }
}

void addMessageToLog(String sender, String text) {
  String fullEntry = sender + " ; " + text;

  // Split long messages across multiple lines so nothing gets cut off horizontally
  while (fullEntry.length() > CHARS_PER_LINE) {
    pushLine(fullEntry.substring(0, CHARS_PER_LINE));
    fullEntry = "  " + fullEntry.substring(CHARS_PER_LINE); // Indent wrapped lines
  }
  pushLine(fullEntry);

  redrawScreen();
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  SPI.begin(TFT_SCK, -1, TFT_MOSI, TFT_CS);
  tft.initR(INITR_BLACKTAB);
  tft.setRotation(0); // Portrait orientation (128 wide x 160 tall)
  tft.fillScreen(ST7735_BLACK);

  tft.setTextColor(ST7735_WHITE);
  tft.setTextSize(1);
  tft.setCursor(4, 10);
  tft.print("Connecting WiFi...");

  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi Connected!");
  tft.fillScreen(ST7735_BLACK);
}

void loop() {
  if (WiFi.status() == WL_CONNECTED) {
    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;
    http.setTimeout(8000);

    if (http.begin(client, bridgeUrl)) {
      http.addHeader("ngrok-skip-browser-warning", "true");
      http.addHeader("bypass-tunnel-reminder", "true");

      int httpCode = http.GET();

      if (httpCode == HTTP_CODE_OK) {
        String payload = http.getString();
        StaticJsonDocument<512> doc;
        DeserializationError error = deserializeJson(doc, payload);

        if (!error) {
          String sender = doc["sender"] | "System";
          String text = doc["text"] | "";
          String fingerprint = sender + ":" + text;

          // Only append when a new message arrives
          if (text.length() > 0 && fingerprint != lastMessageFingerprint) {
            lastMessageFingerprint = fingerprint;

            Serial.println(sender + " ; " + text);
            addMessageToLog(sender, text);
          }
        } else {
          Serial.print("JSON Parse Error: ");
          Serial.println(error.c_str());
        }
      } else {
        Serial.printf("HTTP Error: %d (%s)\n", httpCode, http.errorToString(httpCode).c_str());
      }
      http.end();
    }
  }
  delay(3000);
}