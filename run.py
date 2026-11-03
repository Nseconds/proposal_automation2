import os
from pyngrok import ngrok
from app.main import build_app

PORT = int(os.environ.get("PORT", "8000"))

if __name__ == "__main__":
    try:
        ngrok.set_auth_token("2zMI3DsSW9LJNTZRSAUCvgFq1Ru_5JmoUdNNwFgovD38rZRZX")
        public_url = ngrok.connect(PORT)
        print(f" * Public ngrok URL: {public_url}")
    except Exception as e:
        print(f"ngrok connect notice: {e}")

    demo = build_app()
    demo.launch(server_name="127.0.0.1", server_port=PORT, _app=demo.app)


