import json
import os
import subprocess
import time

import boto3
from awscrt import mqtt
from awsiot import mqtt_connection_builder

ENDPOINT = "a2wlxuy9xfre2u-ats.iot.ap-southeast-2.amazonaws.com"
CLIENT_ID = "raspberrypi-face-auth"
CERT = "certificates/2e1497b9bf4b7c7bdfdd6f0b7a65ca8c1e43025286f586ea96e2343dcbe884e7-certificate.pem.crt"
KEY = "certificates/2e1497b9bf4b7c7bdfdd6f0b7a65ca8c1e43025286f586ea96e2343dcbe884e7-private.pem.key"
CA = "certificates/AmazonRootCA1.pem"

COMMAND_TOPIC = "camera/command"
UPLOAD_TOPIC = "camera/upload"

BUCKET = "face-auth-test-minato"

s3 = boto3.client("s3", region_name="ap-southeast-2")
mqtt_connection = None
is_capturing = False


def capture_and_upload(request_id):
    image_path = f"/tmp/{request_id}.jpg"
    s3_key = f"uploads/{request_id}.jpg"

    print(f"撮影開始: {request_id}")

    try:
        subprocess.run(
            ["fswebcam", "-r", "1280x720", "--no-banner", image_path],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        if not os.path.exists(image_path):
            print(f"撮影ファイルが存在しません: {image_path}")
            return

        print("撮影完了")
        print("S3にアップロード中...")

        s3.upload_file(image_path, BUCKET, s3_key)

        print(f"アップロード完了: {s3_key}")

        upload_message = {
            "request_id": request_id,
            "bucket": BUCKET,
            "s3_key": s3_key,
        }

        mqtt_connection.publish(
            topic=UPLOAD_TOPIC,
            payload=json.dumps(upload_message),
            qos=mqtt.QoS.AT_LEAST_ONCE,
        )

        print("アップロード完了通知を送信しました")

    except subprocess.CalledProcessError as e:
        print(f"撮影コマンドでエラーが発生しました: {e}")

    except Exception as e:
        print(f"撮影またはアップロードでエラーが発生しました: {e}")

    finally:
        if os.path.exists(image_path):
            os.remove(image_path)


def on_command_received(topic, payload, **kwargs):
    global is_capturing

    message = json.loads(payload)
    print(f"命令受信: {message}")

    if message.get("command") != "capture":
        return

    request_id = message.get("request_id")

    if not request_id:
        print("request_id がありません")
        return

    if is_capturing:
        print("撮影中のため，新しい命令を無視しました")
        return

    is_capturing = True

    try:
        capture_and_upload(request_id)

    finally:
        is_capturing = False


def main():
    global mqtt_connection

    print("AWS IoT Coreに接続中...")

    mqtt_connection = mqtt_connection_builder.mtls_from_path(
        endpoint=ENDPOINT,
        cert_filepath=CERT,
        pri_key_filepath=KEY,
        ca_filepath=CA,
        client_id=CLIENT_ID,
        clean_session=False,
        keep_alive_secs=6,
    )

    mqtt_connection.connect().result()
    print("接続完了・命令待ち...")

    subscribe_future, _ = mqtt_connection.subscribe(
        topic=COMMAND_TOPIC,
        qos=mqtt.QoS.AT_LEAST_ONCE,
        callback=on_command_received,
    )
    subscribe_future.result()

    print("face-auth-triggerからの命令を待っています...")

    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()
