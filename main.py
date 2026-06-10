import json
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
COMMAND_TOPIC = "camera/command"  # 命令を受け取るトピック
BUCKET = "face-auth-test-minato"
IMAGE_PATH = "/tmp/capture.jpg"
S3_KEY = "uploads/capture.jpg"
UPLOAD_TOPIC = "camera/upload"
mqtt_connection = None

s3 = boto3.client("s3", region_name="ap-southeast-2")


def capture_and_upload(request_id):
    image_path = f"/tmp/{request_id}.jpg"
    s3_key = f"uploads/{request_id}.jpg"

    print("撮影中...")
    subprocess.run(
        ["fswebcam", "-r", "1280x720", "--no-banner", image_path],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print("撮影完了")
    print("S3にアップロード中...")

    s3.upload_file(image_path, BUCKET, s3_key)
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

    print(f"アップロード完了")


def on_command_received(topic, payload, **kwargs):
    message = json.loads(payload)
    print(f"命令受信: {message}")

    if message.get("command") == "capture":
        request_id = message.get("request_id")

        if not request_id:
            print("request_id error")
            return

        capture_and_upload(request_id)


def main():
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

    # 命令トピックを購読
    subscribe_future, _ = mqtt_connection.subscribe(
        topic=COMMAND_TOPIC, qos=mqtt.QoS.AT_LEAST_ONCE, callback=on_command_received
    )
    subscribe_future.result()

    # 命令を待ち続ける
    print("fath-auth-triggerからの命令を待っています...")
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()
