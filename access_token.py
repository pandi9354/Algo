import requests
import hashlib
import os

class AliceBlueAuth:
    def __init__(self, user_id, api_key):
        self.base_url = "https://ant.aliceblueonline.com/rest/AliceBlueAPIService/api"
        self.user_id = user_id
        self.api_key = api_key

    # Step 1: Fetch Encryption Key
    def get_enc_key(self):
        url = f"{self.base_url}/customer/getAPIEncpkey"
        headers = {"Content-Type": "application/json"}
        body = {"userId": self.user_id}

        try:
            response = requests.post(url, headers=headers, json=body)
            data = response.json()
            print(f"encKey for {self.user_id}:", data)
            return data.get("encKey")
        except Exception as e:
            print("Error fetching encKey:", e)
            return None

    # Step 2: Generate Session Token
    def generate_access_token(self):
        enc_key = self.get_enc_key()
        if not enc_key:
            print("Failed to get encKey")
            return None

        checksum = hashlib.sha256((self.user_id + self.api_key + enc_key).encode()).hexdigest()

        url = f"{self.base_url}/customer/getUserSID"
        headers = {"Content-Type": "application/json"}
        body = {"userId": self.user_id, "userData": checksum}

        try:
            response = requests.post(url, headers=headers, json=body)
            data = response.json()
            print(f"Session Response for {self.user_id}:", data)

            if data.get("stat", "").upper() == "OK":
                session_id = data.get("sessionID")

                # ---------- Save Token in a Unique File ----------
                file_name = f"access_token_{self.user_id}.txt"

                with open(file_name, "w") as f:
                    f.write(session_id)

                print(f"Access Token saved to file: {file_name}")
                return session_id

            else:
                print("Failed to get session:", data)
                return None

        except Exception as e:
            print("Error generating session:", e)
            return None


# ---------- ACCOUNT 1 ----------
user_id_1 = "912455"
api_key_1 = "rX93TMOmB0odBssCrYmUOvtQ2rTTlR7ryivOgpTCUlD3RfmI3OWXRaQxKrLXOthgIY4gtENtNfoRfhmKqUQ1AVgu9K1WZZGly5BGopBSxEHMmCCJPRkqTzjtfJPFLJSx"

auth1 = AliceBlueAuth(user_id_1, api_key_1)
session_id_1 = auth1.generate_access_token()

print("\nFinal Session ID (Account 1):", session_id_1)


# ---------- ACCOUNT 2 ----------
user_id_2 = "1886855"
api_key_2 = "QAl4vBWQcFzXYoWzMgJ3NHxNEUfxXSsE02TbjKkJcZYftJMu3CPgYXfjjUif7Ag9FfPcLfAtAjvjuHeF6De1yB783lziYInWyQYY1m8pHU06TZ8jO0Un6CjvAG9voRu1"

auth2 = AliceBlueAuth(user_id_2, api_key_2)
session_id_2 = auth2.generate_access_token()

print("\nFinal Session ID (Account 2):", session_id_2)





