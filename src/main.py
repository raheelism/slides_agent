import streamlit as st
import os
import json
import base64
import logging
from jinja2 import Environment, FileSystemLoader
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Setup logging
logging.basicConfig(level=logging.INFO, filename='app.log', filemode='w', format='%(asctime)s - %(levelname)s - %(message)s')

def groq_api_call(system_prompt, user_prompt, model="llama-3.1-8b-instant", is_json=False):
    logging.info(f"Initiating Groq API call with model {model}. Is JSON: {is_json}")
    try:
        completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            model=model,
            response_format={"type": "json_object"} if is_json else None
        )
        content = completion.choices[0].message.content
        logging.info("Groq API call successful.")
        return json.loads(content) if is_json else content
    except Exception as e:
        logging.error(f"API call error: {e}", exc_info=True)
        st.error(f"An error occurred during the API call: {e}")
        return None

def normalize_slide_data(slides_data):
    logging.info("Normalizing slide data...")
    normalized_slides = []
    if not slides_data:
        return []
    for slide in slides_data:
        normalized_slides.append({
            "heading": slide.get("title", ""),
            "bullets": slide.get("bullet_points", []),
            "tag": slide.get("tag", "bullet-slide")
        })
    logging.info("Slide data normalized.")
    return normalized_slides

def generate_html_presentation(slides, theme):
    env = Environment(loader=FileSystemLoader("src/templates"))
    theme_css = "white.min.css" if theme == "Light" else "black.min.css"
    base_template = env.from_string('''
    <!doctype html>
    <html>
        <head>
            <meta charset="utf-8">
            <title>Presentation</title>
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.1.0/reveal.min.css">
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.1.0/theme/{{ theme_css }}">
        </head>
        <body>
            <div class="reveal">
                <div class="slides">
                    {% for slide in slides %}
                        {% set template_name = slide.tag + '.html' if slide.tag else 'bullet-slide.html' %}
                        {% include template_name ignore missing %}
                    {% endfor %}
                </div>
            </div>
            <script src="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.1.0/reveal.min.js"></script>
            <script>
                Reveal.initialize();
            </script>
        </body>
    </html>
    ''')

    rendered_slides = []
    for slide in slides:
        template_name = f"{slide.get('tag', 'bullet-slide')}.html"
        try:
            template = env.get_template(template_name)
            rendered_slides.append(template.render(slide))
        except Exception as e:
            logging.warning(f"Template not found for tag: {slide.get('tag')}. Using default. Error: {e}")
            template = env.get_template('bullet-slide.html')
            rendered_slides.append(template.render(slide))

    final_html = base_template.render(slides=rendered_slides, theme_css=theme_css)
    return final_html

def main():
    try:
        st.title("Automated Lecture Slide Generator")
        lecture_title = st.text_input("Enter Lecture Title")
        raw_content = st.text_area("Paste Raw Content", height=200)

        col1, col2 = st.columns(2)
        with col1:
            theme = st.selectbox("Select Theme", ["Light", "Dark"])
            num_slides = st.slider("Number of Slides", 10, 25, 15)
        with col2:
            image_preference = st.radio("Include Images?", ["Yes", "No"])

        if 'slides' not in st.session_state:
            st.session_state.slides = []
        if 'approved' not in st.session_state:
            st.session_state.approved = False

        if st.button("Generate Slides"):
            if lecture_title and raw_content:
                optimize_prompt = "You are an expert content optimizer..."
                outline_prompt = f"You are a slide generation assistant..."
                slides_prompt = f"Generate {num_slides} slides..."

                optimized = groq_api_call(optimize_prompt, raw_content)
                if optimized:
                    outline = groq_api_call(outline_prompt, optimized)
                    if outline:
                        slides_data = groq_api_call(slides_prompt, outline, is_json=True)
                        if slides_data:
                            normalized_slides = normalize_slide_data(slides_data.get("slides", []))
                            st.session_state.slides = normalized_slides
                            st.session_state.approved = False

        if st.session_state.slides and not st.session_state.approved:
            st.subheader("Review and Edit Slides:")
            for i, slide in enumerate(st.session_state.slides):
                with st.expander(f"Slide {i+1}: {slide.get('heading', 'No Title')}", expanded=True):
                    slide['heading'] = st.text_input("Heading", value=slide.get('heading', ''), key=f"heading_{i}")
                    slide['bullets'] = st.text_area("Bullets", value="\\n".join(slide.get('bullets', [])), key=f"bullets_{i}").split('\\n')
                    slide['tag'] = st.text_input("Tag", value=slide.get('tag', ''), key=f"tag_{i}")
            if st.button("Approve Slides"):
                st.session_state.approved = True
                st.success("Slides approved!")

        if st.session_state.approved:
            st.subheader("Final Presentation")
            html_presentation = generate_html_presentation(st.session_state.slides, theme)
            st.download_button("Download Presentation", html_presentation, "presentation.html", "text/html")
            st.components.v1.html(html_presentation, height=600, scrolling=True)

    except Exception as e:
        logging.error("An unexpected error occurred in the application.", exc_info=True)
        st.error(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()
