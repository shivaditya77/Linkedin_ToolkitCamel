import os
import json
from datetime import datetime

import streamlit as st
import pandas as pd

from agent import (
    generate_simple_post,
    generate_pro_post,
    generate_content_calendar,
    generate_hashtags,
    generate_comment_reply,
    tools,                  # LinkedInToolkit instance (text-only)
    create_post_with_image  # text + image posting
)

# --------------------------- UI CONFIG ---------------------------

st.set_page_config(
    page_title="LinkedIn AI Automation Pro",
    layout="wide",
)
# ---------- CAMEL + LinkedIn Header ----------

st.markdown(""" 
<style>
.camel-header {
  margin-top: 10px;
  margin-bottom: 20px;
}
.camel-main-title {
  font-size: 36px;
  font-weight: 800;
  display: flex;
  align-items: center;
  gap: 16px;
}
.camel-main-title img {
  height: 56px;
  vertical-align: middle;
  border-radius: 12px;
}
.camel-subtitle {
  font-size: 16px;
  color: #666666;
  margin-top: 4px;
}
</style>

<div class="camel-header">
  <div class="camel-main-title">
    LinkedIn AI Automation
    <img src="https://repository-images.githubusercontent.com/615510678/93880a8f-edb6-4ef2-88d1-abff2651702e" alt="Camel-AI Logo">
  </div>
  <div class="camel-subtitle">
    Powered by CAMEL AI + Groq + LinkedIn API
  </div>
  <br>
</div>
""", unsafe_allow_html=True)


DATA_DIR = "data"
POSTS_LOG_FILE = os.path.join(DATA_DIR, "posts_log.json")
os.makedirs(DATA_DIR, exist_ok=True)


# --------------------------- Helpers ---------------------------

def load_posts_log():
    if not os.path.exists(POSTS_LOG_FILE):
        return []
    try:
        with open(POSTS_LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []


def save_posts_log(log_list):
    with open(POSTS_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log_list, f, ensure_ascii=False, indent=2)


def add_post_log(topic, content, post_id=None, mode="simple"):
    logs = load_posts_log()
    logs.append(
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "topic": topic,
            "mode": mode,
            "post_id": post_id,
            "length": len(content),
            "content": content,
        }
    )
    save_posts_log(logs)


# --------------------------- UI START ---------------------------

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Create Post", "Content Calendar", "Auto Reply", "Delete Post", "Analytics"]
)

# ======================================================
# TAB 1 – Create LinkedIn Post
# ======================================================
with tab1:
    st.header("✍️ Create LinkedIn Post")

    col_left, col_right = st.columns([2, 1])

    # ---------------- LEFT SIDE ----------------
    with col_left:
        topic = st.text_area(
            "Topic / idea",
            height=100,
            placeholder="e.g. How AI agents changed my productivity workflow",
        )

        persona = st.selectbox(
            "Persona (for PRO Mode)",
            ["educator", "storyteller", "founder", "mentor", "coder"],
            index=0,
        )

        audience = st.text_input(
            "Target audience",
            value="developers",
        )

        mode = st.radio(
            "Post generation mode",
            ["Simple", "Pro (Writer + Editor Agents)"],
            horizontal=True,
        )

        add_hashtags = st.checkbox("Generate & attach hashtags", value=True)
        hashtag_niche = st.text_input("Hashtag niche", value="AI, coding, productivity")

        if st.button("Generate Post", type="primary"):
            if not topic.strip():
                st.error("Please enter a topic.")
            else:
                with st.spinner("Generating post..."):
                    if mode.startswith("Simple"):
                        post = generate_simple_post(topic)
                        draft = None
                        mode_used = "simple"
                    else:
                        post, draft = generate_pro_post(topic, persona, audience)
                        mode_used = "pro"

                    if add_hashtags:
                        tags = generate_hashtags(topic, niche=hashtag_niche, count=7)

                        # avoid exceeding 3000 chars
                        if len(post) + len(tags) < 3000:
                            post = f"{post}\n\n{tags}"

                st.success("Post generated successfully! 🎉")

                st.subheader("Final Post")
                st.write(post)

                st.caption(f"Character count: {len(post)}/3000")

                if draft:
                    with st.expander("Show Writer Agent Draft"):
                        st.write(draft)

                st.code(post, language="markdown")

                st.session_state["generated_post"] = post
                st.session_state["generated_topic"] = topic
                st.session_state["generated_mode"] = mode_used

    # ---------------- RIGHT SIDE ----------------
    with col_right:
        st.subheader("🔗 Post to LinkedIn")

        if "generated_post" not in st.session_state:
            st.info("Generate a post to enable this section.")
        else:
            txt = st.session_state["generated_post"]
            st.text_area("Preview", txt, height=200)
            st.caption(f"Character count: {len(txt)}/3000")

            # 🔹 Optional image upload
            uploaded_image = st.file_uploader(
                "Optional image (JPG/PNG)",
                type=["jpg", "jpeg", "png"]
            )

            if uploaded_image is not None:
                st.caption(f"Selected image: {uploaded_image.name}")

            if st.button("Post to LinkedIn now 🚀"):
                try:
                    final_text = txt

                    # safety trim before sending to LinkedIn
                    if len(final_text) > 3000:
                        st.warning(
                            f"Your post has {len(final_text)} characters. "
                            f"Auto-trimming to 2950..."
                        )
                        final_text = final_text[:2950] + "..."

                    st.info(f"Final length being sent: {len(final_text)} chars")

                    # 🔹 Text+Image vs Text-only
                    if uploaded_image is not None:
                        st.info("Posting TEXT + IMAGE via LinkedIn UGC API...")
                        res = create_post_with_image(final_text, uploaded_image)
                        post_id = res.get("id")
                    else:
                        st.info("Posting TEXT ONLY via LinkedInToolkit...")
                        res = tools.create_post(final_text)
                        post_id = (
                            res.get("post_id")
                            or res.get("id")
                            or res.get("Post ID")
                            or res.get("urn")
                        )

                    st.success(f"Posted Successfully! Post ID: {post_id}")

                    add_post_log(
                        topic=st.session_state["generated_topic"],
                        content=final_text,
                        post_id=post_id,
                        mode=st.session_state["generated_mode"],
                    )

                except Exception as e:
                    st.error(f"Error posting to LinkedIn: {e}")


# ======================================================
# TAB 2 – Content Calendar
# ======================================================
with tab2:
    st.header("📅 AI-Generated Content Calendar")

    niche = st.text_input("Niche", value="AI for developers")
    n_days = st.slider("Days", 3, 14, 7)

    if st.button("Generate Calendar"):
        with st.spinner("Generating calendar..."):
            cal = generate_content_calendar(n_days=n_days, niche=niche)

        st.subheader(f"{n_days}-Day Content Plan")
        st.write(cal)


# ======================================================
# TAB 3 – Auto Reply
# ======================================================
with tab3:
    st.header("💬 Auto Reply to LinkedIn Comments")

    comment = st.text_area("Paste comment")
    tone = st.selectbox("Tone", ["friendly", "professional", "casual"])

    if st.button("Generate Reply"):
        if not comment.strip():
            st.error("Paste a comment first.")
        else:
            with st.spinner("Generating reply..."):
                reply = generate_comment_reply(comment, tone)

            st.success("Reply generated!")
            st.write(reply)
            st.code(reply)


# ======================================================
# TAB 4 – Delete LinkedIn Post
# ======================================================
with tab4:
    st.header("🗑️ Delete a LinkedIn Post")

    post_id = st.text_input("LinkedIn Post ID")

    if st.button("Delete Post"):
        if not post_id.strip():
            st.error("Enter Post ID first.")
        else:
            try:
                with st.spinner("Deleting post..."):
                    res = tools.delete_post(post_id)
                st.success(str(res))
            except Exception as e:
                st.error(f"Error deleting post: {e}")


# ======================================================
# TAB 5 – Analytics
# ======================================================
with tab5:
    st.header("📊 Post Analytics (Local Log)")

    logs = load_posts_log()

    if not logs:
        st.info("No posts logged yet.")
    else:
        df = pd.DataFrame(logs)

        st.subheader("All Posts Log")
        st.dataframe(df)

        st.subheader("Basic Stats")
        col1, col2, col3 = st.columns(3)

        col1.metric("Total Posts", len(df))
        col2.metric("Avg Length", int(df["length"].mean()))
        col3.metric("PRO Posts", int((df["mode"] == "pro").sum()))

        with st.expander("Last 3 Posts"):
            for _, row in df.tail(3).iterrows():
                st.markdown(f"### {row['topic']} — {row['timestamp']}")
                st.write(row["content"])
                st.markdown("---")
