import os
from dotenv import load_dotenv
from pychpp import CHPP

load_dotenv()

CONSUMER_KEY = os.getenv("CHPP_CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CHPP_CONSUMER_SECRET")
ACCESS_TOKEN = os.getenv("CHPP_ACCESS_TOKEN")
ACCESS_TOKEN_SECRET = os.getenv("CHPP_ACCESS_TOKEN_SECRET")


def authenticate():
    """Run first-time OAuth 1.0a authorization flow to obtain user tokens."""
    chpp = CHPP(CONSUMER_KEY, CONSUMER_SECRET)
    auth = chpp.get_auth(callback_url="oob")
    print("1. Open this URL in your browser and authorize the app:")
    print(auth["url"])
    code = input("2. Enter the verification code provided by Hattrick: ").strip()
    tokens = chpp.get_access_token(
        request_token=auth["request_token"],
        request_token_secret=auth["request_token_secret"],
        code=code,
    )
    print("\nSave these tokens in your local .env file:")
    print(f"CHPP_ACCESS_TOKEN={tokens['key']}")
    print(f"CHPP_ACCESS_TOKEN_SECRET={tokens['secret']}")


def run_analysis():
    """Fetch basic team, youth academy, and regional data on user demand."""
    chpp = CHPP(
        CONSUMER_KEY,
        CONSUMER_SECRET,
        ACCESS_TOKEN,
        ACCESS_TOKEN_SECRET,
    )

    team = chpp.team()
    print(f"Manager Team: {team.name} (ID: {team.id})")
    print(f"Region ID: {team.region_id} | League ID: {team.league_id}")

    if team.youth_team_id:
        youth_team = chpp.youth_team(team.youth_team_id)
        print(f"Youth Academy: {youth_team.name} (ID: {youth_team.id})")
    else:
        print("No active youth academy found for this team.")


if __name__ == "__main__":
    if not CONSUMER_KEY or not CONSUMER_SECRET:
        print("Missing CHPP_CONSUMER_KEY or CHPP_CONSUMER_SECRET in .env file.")
    elif not ACCESS_TOKEN or not ACCESS_TOKEN_SECRET:
        authenticate()
    else:
        run_analysis()
