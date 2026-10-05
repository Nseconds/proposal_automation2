from pyngrok import ngrok
from app.main import build_app

if __name__ == "__main__":
    ngrok.set_auth_token("2zMI3DsSW9LJNTZRSAUCvgFq1Ru_5JmoUdNNwFgovD38rZRZX")

    public_url = ngrok.connect(7860)
    print(f" * Public ngrok URL: {public_url}")
    build_app().launch()

