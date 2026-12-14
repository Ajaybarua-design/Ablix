"""Run ONCE on your own computer to get GBP_REFRESH_TOKEN.

1. pip install google-auth-oauthlib
2. Download the OAuth client JSON (Desktop app) from Google Cloud Console
   and save it as client_secret.json next to this script's folder.
3. python scripts/get_refresh_token.py
   A browser opens: sign in with the Google account that manages both
   Business Profiles and allow access. The refresh token is printed.
Do NOT commit client_secret.json or the token. Put them in GitHub Secrets.
"""
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", scopes=["https://www.googleapis.com/auth/business.manage"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nGBP_CLIENT_ID     =", creds.client_id)
print("GBP_CLIENT_SECRET =", creds.client_secret)
print("GBP_REFRESH_TOKEN =", creds.refresh_token)
