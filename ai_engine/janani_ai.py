import os
from cerebras.cloud.sdk import Cerebras

# Replace with your actual API key
client = Cerebras(api_key="csk-v8cjwkkx2f2ch2entke684y5jekvk36n8xvy48nh4n35vxnk")

def get_chatbot_response(prompt):
    """General health tips for the sidebar"""
    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are Janani AI, a helpful maternal health assistant. Give short, supportive tips in simple language."},
                {"role": "user", "content": prompt}
            ],
            model="llama3.1-8b",
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: {e}"

def get_janani_voice_response(text, lang_code):
    """Processes symptoms and gives a advice response"""
    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": f"The patient spoke in {lang_code}. Triage the symptom and give a calming advice for a pregnant woman."},
                {"role": "user", "content": text}
            ],
            model="llama3.1-8b",
        )
        msg = response.choices[0].message.content
        return msg, None 
    except Exception as e:
        return f"Error: {e}", None