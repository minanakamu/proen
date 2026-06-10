import json
import time

from awscrt import mqtt
from awsiot import mqtt_connection_builder

ENDPOINT = "a2wlxuy9xfre2u-ats.iot.ap-southeast-2.amazonaws.com"
CLIENT_ID = "raspberrypi-face-auth"
CERT = "certificates/2e1497b9bf4b7c7bdfdd6f0b7a65ca8c1e43025286f586ea96e2343dcbe884e7-certificate.pem.crt"
KEY = "certificates/2e1497b9bf4b7c7bdfdd6f0b7a65ca8c1e43025286f586ea96e2343dcbe884e7-private.pem.key"
CA = "certificates/AmazonRootCA1.pem"
PUBLISH_TOPIC = "camera/upload"
SUBSCRIBE_TOPIC = "face/auth/result"
S3_KEY = "my_face.jpeg"


def on_message_received(topic, payload, **kwargs):
    result = json.loads(payload)
    print("\n===== 認証結果 =====")
    if result.get("authenticated"):
        print(f"認証成功！")
        print(f"   名前: {result.get('name')}")
        print(f"   一致度: {result.get('confidence')}%")
    else:
        print(f"認証失敗")
    print("===================\n")


# MQTT接続
mqtt_connection = mqtt_connection_builder.mtls_from_path(
    endpoint=ENDPOINT,
    cert_filepath=CERT,
    pri_key_filepath=KEY,
    ca_filepath=CA,
    client_id=CLIENT_ID,
    clean_session=False,
    keep_alive_secs=6,
)

print("接続中...")
mqtt_connection.connect().result()
print("接続完了！")

subscribe_future, _ = mqtt_connection.subscribe(
    topic=SUBSCRIBE_TOPIC, qos=mqtt.QoS.AT_LEAST_ONCE, callback=on_message_received
)
subscribe_future.result()
print(f"'{SUBSCRIBE_TOPIC}' を購読開始")

# S3キー名を送信してLambdaを起動
message = {"s3_key": S3_KEY}
mqtt_connection.publish(
    topic=PUBLISH_TOPIC, payload=json.dumps(message), qos=mqtt.QoS.AT_LEAST_ONCE
)
print(f"認証リクエスト送信: {S3_KEY}")

# 結果を10秒待つ
print("結果を待っています...")
time.sleep(10)

mqtt_connection.disconnect().result()
