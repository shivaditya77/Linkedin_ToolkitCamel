import os
import requests
from dotenv import load_dotenv
from camel.models import ModelFactory
from camel.types import ModelPlatformType
from camel.configs import GroqConfig
from camel.agents import ChatAgent
from camel.toolkits import LinkedInToolkit

# --------------------------------------------------
# Load environment variables
# --------------------------------------------------

load_dotenv("api.env")

LINKEDIN_ACCESS_TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN")

if not LINKEDIN_ACCESS_TOKEN:
    raise ValueError("❌ LINKEDIN_ACCESS_TOKEN missing in .env file")

# --------------------------------------------------
# Initialize LinkedIn Toolkit
# --------------------------------------------------

tools = LinkedInToolkit()   # Toolkit reads token from ENV automatically

# --------------------------------------------------
# Utility: Trim text to LinkedIn character limit
# --------------------------------------------------

def trim_to_limit(text: str, limit: int = 2900):
    """Ensure final post stays inside LinkedIn's 3000 char limit."""
    if len(text) <= limit:
        return text
    return text[:limit - 10] + "..."

# --------------------------------------------------
# Groq Model Setup
# --------------------------------------------------

def get_groq_model(temperature: float = 0.4):
    model = ModelFactory.create(
        model_platform=ModelPlatformType.GROQ,
        model_type="llama-3.1-8b-instant",
        model_config_dict=GroqConfig(temperature=temperature).as_dict(),
    )
    return model


# --------------------------------------------------
# PRO POST GENERATOR
# --------------------------------------------------

def generate_pro_post(topic: str, persona: str = "educator", audience: str = "developers"):

    writer_model = get_groq_model(temperature=0.6)
    writer_agent = ChatAgent(
        system_message="You are an expert LinkedIn content creator.",
        model=writer_model,
    )

    prompt_writer = f"""
    Topic: "{topic}"
    Persona: {persona}
    Primary audience: {audience}

    Write a detailed draft for a LinkedIn post.
    Keep it between 400 and 1500 characters.
    """

    draft_text = writer_agent.step(prompt_writer).msgs[0].content.strip()

    editor_model = get_groq_model(temperature=0.3)
    editor_agent = ChatAgent(
        system_message=(
            "You are a senior LinkedIn editor. "
            "Rewrite the draft into a polished LinkedIn post. "
            "RULES: \n"
            "- Final output MUST be under 2500 characters.\n"
            "- Use short paragraphs.\n"
            "- Keep tone conversational.\n"
            "- Add a strong hook.\n"
            "- Add a clear CTA.\n"
        ),
        model=editor_model,
    )

    prompt_editor = f"""
    Rewrite this into a professional LinkedIn post:

    {draft_text}

    Remember: FINAL text MUST be UNDER 2500 characters.
    """

    final_text = editor_agent.step(prompt_editor).msgs[0].content.strip()

    # Ensure safe LinkedIn posting
    final_text = trim_to_limit(final_text)

    return final_text, draft_text


# --------------------------------------------------
# SIMPLE POST GENERATOR
# --------------------------------------------------

def generate_simple_post(topic: str):
    model = get_groq_model(temperature=0.35)
    agent = ChatAgent(
        system_message="You are a professional LinkedIn content writer.",
        model=model,
    )

    prompt = f"""
    Write a short LinkedIn post on "{topic}".
    Keep it between 150–800 characters.
    """

    text = agent.step(prompt).msgs[0].content.strip()

    return trim_to_limit(text)


# --------------------------------------------------
# HASHTAG GENERATOR
# --------------------------------------------------

def generate_hashtags(topic: str, niche: str = "tech", count: int = 7):
    model = get_groq_model(temperature=0.5)
    agent = ChatAgent(
        system_message="You are an expert hashtag strategist.",
        model=model,
    )

    prompt = f"Generate {count} simple hashtags for {topic} in {niche}."

    tags = agent.step(prompt).msgs[0].content.strip()

    return trim_to_limit(tags)


# --------------------------------------------------
# CONTENT CALENDAR GENERATOR
# --------------------------------------------------

def generate_content_calendar(n_days: int = 7, niche: str = "AI for developers"):
    model = get_groq_model(temperature=0.4)
    agent = ChatAgent(
        system_message="You are a LinkedIn content strategist.",
        model=model,
    )

    prompt = f"Create a {n_days}-day content plan for {niche}."

    return agent.step(prompt).msgs[0].content.strip()


# --------------------------------------------------
# COMMENT AUTO-REPLY GENERATOR
# --------------------------------------------------

def generate_comment_reply(comment: str, tone: str = "friendly"):
    model = get_groq_model(temperature=0.5)
    agent = ChatAgent(
        system_message="Write a helpful, warm reply.",
        model=model,
    )

    prompt = f"Reply ({tone} tone) to this comment:\n{comment}"

    reply = agent.step(prompt).msgs[0].content.strip()

    return trim_to_limit(reply)


# --------------------------------------------------
# IMAGE + TEXT POST TO LINKEDIN (DIRECT API)
# --------------------------------------------------

def get_member_urn():
    """
    Get current member URN using /v2/userinfo (OpenID Connect).
    Requires: openid, profile scopes (which you already have).
    """
    access_token = os.getenv("LINKEDIN_ACCESS_TOKEN")
    headers = {
        "Authorization": f"Bearer {access_token}",
    }
    resp = requests.get("https://api.linkedin.com/v2/userinfo", headers=headers)
    resp.raise_for_status()
    data = resp.json()
    sub = data["sub"]  # unique user id
    return f"urn:li:person:{sub}"


def create_post_with_image(text: str, uploaded_file) -> dict:
    """
    1) Register image upload
    2) Upload binary image
    3) Create UGC post with that image + text
    """
    access_token = os.getenv("LINKEDIN_ACCESS_TOKEN")
    member_urn = get_member_urn()

    # ---------- 1) Register upload ----------
    register_url = "https://api.linkedin.com/v2/assets?action=registerUpload"
    headers_json = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    register_payload = {
        "registerUploadRequest": {
            "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
            "owner": member_urn,
            "serviceRelationships": [
                {
                    "relationshipType": "OWNER",
                    "identifier": "urn:li:userGeneratedContent",
                }
            ],
        }
    }

    reg_resp = requests.post(register_url, headers=headers_json, json=register_payload)
    reg_resp.raise_for_status()
    reg_data = reg_resp.json()

    asset_urn = reg_data["value"]["asset"]
    upload_url = reg_data["value"]["uploadMechanism"][
        "com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"
    ]["uploadUrl"]

    # ---------- 2) Upload binary image ----------
    image_bytes = uploaded_file.getvalue()  # from Streamlit UploadedFile
    upload_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": uploaded_file.type or "application/octet-stream",
    }
    up_resp = requests.put(upload_url, headers=upload_headers, data=image_bytes)
    if up_resp.status_code not in (200, 201):
        raise RuntimeError(
            f"Image upload failed: {up_resp.status_code}, {up_resp.text}"
        )

    # ---------- 3) Create UGC post with image ----------
    ugc_url = "https://api.linkedin.com/v2/ugcPosts"
    ugc_payload = {
        "author": member_urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text},
                "shareMediaCategory": "IMAGE",
                "media": [
                    {
                        "status": "READY",
                        "media": asset_urn,
                    }
                ],
            }
        },
        "visibility": {
            "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
        },
    }

    ugc_resp = requests.post(ugc_url, headers=headers_json, json=ugc_payload)
    ugc_resp.raise_for_status()
    return ugc_resp.json()
