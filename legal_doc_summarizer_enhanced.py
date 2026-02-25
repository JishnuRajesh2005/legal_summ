import streamlit as st
import requests
import json
from gtts import gTTS
import tempfile
import os
from pathlib import Path
import PyPDF2
import docx
import base64
import time
import speech_recognition as sr

# Page configuration
st.set_page_config(
    page_title="Legal Document Summarizer AI - Enhanced",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1E3A8A;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #64748B;
        text-align: center;
        margin-bottom: 2rem;
    }
    .feature-box {
        background-color: #F1F5F9;
        padding: 1.5rem;
        border-radius: 10px;
        margin: 1rem 0;
        border-left: 4px solid #3B82F6;
    }
    .summary-box {
        background-color: #EFF6FF;
        padding: 1.5rem;
        border-radius: 10px;
        margin: 1rem 0;
        border: 2px solid #3B82F6;
    }
    .voice-recording {
        background-color: #FEF2F2;
        padding: 1rem;
        border-radius: 8px;
        border: 2px dashed #EF4444;
        text-align: center;
        margin: 1rem 0;
    }
    .stButton>button {
        background-color: #3B82F6;
        color: white;
        font-weight: 600;
        border-radius: 8px;
        padding: 0.5rem 2rem;
        border: none;
        width: 100%;
    }
    .stButton>button:hover {
        background-color: #2563EB;
    }
    .record-button>button {
        background-color: #EF4444;
    }
    .record-button>button:hover {
        background-color: #DC2626;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if 'summary' not in st.session_state:
    st.session_state.summary = ""
if 'audio_file' not in st.session_state:
    st.session_state.audio_file = None
if 'voice_text' not in st.session_state:
    st.session_state.voice_text = ""
if 'recording' not in st.session_state:
    st.session_state.recording = False

# Functions
def extract_text_from_pdf(file):
    """Extract text from PDF file"""
    try:
        pdf_reader = PyPDF2.PdfReader(file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        st.error(f"Error reading PDF: {str(e)}")
        return None

def extract_text_from_docx(file):
    """Extract text from DOCX file"""
    try:
        doc = docx.Document(file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    except Exception as e:
        st.error(f"Error reading DOCX: {str(e)}")
        return None

def extract_text_from_txt(file):
    """Extract text from TXT file"""
    try:
        return file.read().decode('utf-8')
    except Exception as e:
        st.error(f"Error reading TXT: {str(e)}")
        return None

def record_voice_input(language="en-IN"):
    """Record voice input from microphone"""
    recognizer = sr.Recognizer()
    
    try:
        with sr.Microphone() as source:
            st.info("🎤 Listening... Speak now!")
            recognizer.adjust_for_ambient_noise(source, duration=1)
            audio = recognizer.listen(source, timeout=10, phrase_time_limit=30)
            
        st.info("🔄 Processing speech...")
        
        # Recognize speech based on language
        if language == "Tamil":
            text = recognizer.recognize_google(audio, language="ta-IN")
        else:
            text = recognizer.recognize_google(audio, language="en-IN")
        
        return text
        
    except sr.UnknownValueError:
        st.error("Could not understand audio. Please try again.")
        return None
    except sr.RequestError as e:
        st.error(f"Error with speech recognition service: {e}")
        return None
    except sr.WaitTimeoutError:
        st.error("Listening timed out. Please try again.")
        return None
    except Exception as e:
        st.error(f"Error: {str(e)}")
        return None

def summarize_with_llama(text, language="English"):
    """Generate summary using Ollama Llama3"""
    try:
        # Prepare the prompt based on language
        if language == "Tamil":
            prompt = f"""நீங்கள் ஒரு சட்ட ஆவண நிபுணர். கீழே உள்ள சட்ட ஆவணத்தை தமிழில் சுருக்கமாக்கவும். முக்கியமான புள்ளிகள், விதிமுறைகள் மற்றும் நிபந்தனைகளை தெளிவாக விளக்கவும்.

சட்ட ஆவணம்:
{text}

தயவுசெய்து மேலே உள்ள ஆவணத்தின் விரிவான சுருக்கத்தை தமிழில் வழங்கவும். முக்கியமான சட்ட விதிமுறைகள், உரிமைகள், கடமைகள் மற்றும் நிபந்தனைகளை சேர்க்கவும்."""
        else:
            prompt = f"""You are a legal document expert. Summarize the following legal document in clear, simple English. Focus on the key points, terms, and conditions that a layperson should understand.

Legal Document:
{text}

Please provide a comprehensive summary that includes:
1. Main purpose of the document
2. Key parties involved
3. Important rights and obligations
4. Critical terms and conditions
5. Any deadlines or important dates
6. Potential risks or liabilities

Make it easy to understand for someone without legal expertise."""

        # Call Ollama API
        response = requests.post(
            'http://localhost:11434/api/generate',
            json={
                'model': 'llama3',
                'prompt': prompt,
                'stream': False
            },
            timeout=120
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get('response', 'No summary generated')
        else:
            return f"Error: Unable to connect to Ollama (Status code: {response.status_code})"
    
    except requests.exceptions.ConnectionError:
        return "Error: Cannot connect to Ollama. Please ensure Ollama is running (ollama serve)"
    except requests.exceptions.Timeout:
        return "Error: Request timed out. The document might be too long."
    except Exception as e:
        return f"Error: {str(e)}"

def text_to_speech(text, language="en"):
    """Convert text to speech"""
    try:
        # Language codes for gTTS
        lang_code = "ta" if language == "Tamil" else "en"
        
        # Generate speech
        tts = gTTS(text=text, lang=lang_code, slow=False)
        
        # Save to temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
        tts.save(temp_file.name)
        
        return temp_file.name
    except Exception as e:
        st.error(f"Error generating speech: {str(e)}")
        return None

def get_audio_player(audio_file):
    """Create HTML audio player"""
    with open(audio_file, 'rb') as f:
        audio_bytes = f.read()
    audio_base64 = base64.b64encode(audio_bytes).decode()
    audio_html = f"""
        <audio controls autoplay style="width: 100%;">
            <source src="data:audio/mp3;base64,{audio_base64}" type="audio/mp3">
        </audio>
    """
    return audio_html

# Main UI
st.markdown('<h1 class="main-header">⚖️ Legal Document Summarizer AI</h1>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Enhanced Version with Voice Input & Output Support</p>', unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("📋 About")
    st.markdown("""
    This AI-powered tool helps you understand complex legal documents by:
    - 📄 Extracting text from PDF, DOCX, and TXT files
    - 🎤 Voice input in Tamil & English
    - 🤖 Generating concise summaries using Llama3
    - 🗣️ Providing voice output in Tamil & English
    - ⚡ Processing documents instantly
    """)
    
    st.header("⚙️ Settings")
    language = st.selectbox(
        "Select Language / மொழியைத் தேர்ந்தெடுக்கவும்",
        ["English", "Tamil"],
        help="Choose the language for summary and voice output"
    )
    
    voice_enabled = st.checkbox("🔊 Enable Voice Output", value=True)
    voice_input_enabled = st.checkbox("🎤 Enable Voice Input", value=False)
    
    st.header("ℹ️ Instructions")
    st.markdown("""
    1. Select your preferred language
    2. Choose input method:
       - Upload document
       - Paste text
       - **NEW**: Use voice input
    3. Click 'Generate Summary'
    4. Listen to the summary (if enabled)
    
    **Supported formats:** PDF, DOCX, TXT
    """)
    
    st.header("🎓 Project Info")
    st.info("""
    **Developed by:**
    - Riordan Joe M
    - Jishnu R
    - Vyomesh B
    - George M
    
    **Guide:** Dr. Papitha Christobel
    **Dept:** III BCA DS B
    """)

# Main content area
col1, col2 = st.columns([1, 1])

with col1:
    st.markdown('<div class="feature-box">', unsafe_allow_html=True)
    st.subheader("📤 Input Method")
    
    input_method = st.radio(
        "Choose input method:",
        ["Upload Document", "Paste Text", "Voice Input"],
        horizontal=True
    )
    
    document_text = ""
    
    if input_method == "Upload Document":
        uploaded_file = st.file_uploader(
            "Upload your legal document",
            type=['pdf', 'docx', 'txt'],
            help="Upload PDF, DOCX, or TXT files"
        )
        
        if uploaded_file:
            file_type = uploaded_file.name.split('.')[-1].lower()
            
            with st.spinner(f"Reading {file_type.upper()} file..."):
                if file_type == 'pdf':
                    document_text = extract_text_from_pdf(uploaded_file)
                elif file_type == 'docx':
                    document_text = extract_text_from_docx(uploaded_file)
                elif file_type == 'txt':
                    document_text = extract_text_from_txt(uploaded_file)
            
            if document_text:
                st.success(f"✅ File loaded successfully! ({len(document_text)} characters)")
                with st.expander("📄 View extracted text"):
                    st.text_area("Document content:", document_text, height=200, disabled=True)
    
    elif input_method == "Paste Text":
        document_text = st.text_area(
            "Paste your legal document here:",
            height=300,
            placeholder="Enter or paste the legal document text here..."
        )
    
    else:  # Voice Input
        st.markdown('<div class="voice-recording">', unsafe_allow_html=True)
        st.markdown("### 🎤 Voice Input")
        st.markdown(f"**Language:** {language}")
        
        col_a, col_b = st.columns(2)
        
        with col_a:
            if st.button("🎙️ Start Recording", key="record", use_container_width=True):
                with st.spinner("Recording..."):
                    voice_text = record_voice_input(language)
                    if voice_text:
                        st.session_state.voice_text = voice_text
                        st.success("✅ Voice recorded successfully!")
        
        with col_b:
            if st.button("🗑️ Clear Voice Text", key="clear_voice", use_container_width=True):
                st.session_state.voice_text = ""
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        if st.session_state.voice_text:
            st.info("📝 Recognized Text:")
            document_text = st.text_area(
                "Edit if needed:",
                value=st.session_state.voice_text,
                height=200
            )
        else:
            st.warning("⚠️ Click 'Start Recording' to input text via voice")
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Generate button
    if st.button("🚀 Generate Summary", use_container_width=True):
        if document_text and len(document_text.strip()) > 50:
            with st.spinner(f"Generating summary in {language}... This may take a moment..."):
                summary = summarize_with_llama(document_text, language)
                st.session_state.summary = summary
                
                # Generate voice if enabled
                if voice_enabled and not summary.startswith("Error"):
                    with st.spinner("Generating voice output..."):
                        audio_file = text_to_speech(summary, language)
                        st.session_state.audio_file = audio_file
        else:
            st.warning("⚠️ Please provide a legal document with at least 50 characters.")

with col2:
    st.markdown('<div class="feature-box">', unsafe_allow_html=True)
    st.subheader("📝 Summary Output")
    
    if st.session_state.summary:
        st.markdown('<div class="summary-box">', unsafe_allow_html=True)
        st.markdown(st.session_state.summary)
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Voice output
        if voice_enabled and st.session_state.audio_file:
            st.subheader("🔊 Listen to Summary")
            audio_html = get_audio_player(st.session_state.audio_file)
            st.markdown(audio_html, unsafe_allow_html=True)
            
            # Download button for audio
            with open(st.session_state.audio_file, 'rb') as f:
                st.download_button(
                    label="⬇️ Download Audio",
                    data=f,
                    file_name=f"summary_{language}.mp3",
                    mime="audio/mp3"
                )
        
        # Download summary as text
        st.download_button(
            label="⬇️ Download Summary (Text)",
            data=st.session_state.summary,
            file_name=f"legal_summary_{language}.txt",
            mime="text/plain"
        )
        
        # Clear button
        if st.button("🗑️ Clear Summary"):
            st.session_state.summary = ""
            st.session_state.audio_file = None
            st.session_state.voice_text = ""
            if st.session_state.audio_file and os.path.exists(st.session_state.audio_file):
                os.remove(st.session_state.audio_file)
            st.rerun()
    else:
        st.info("👆 Choose an input method and click 'Generate Summary'")
    
    st.markdown('</div>', unsafe_allow_html=True)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #64748B; padding: 1rem;'>
    <p>⚖️ Legal Document Summarizer AI - Enhanced Edition | Powered by Ollama Llama3 | Built with Streamlit</p>
    <p style='font-size: 0.9rem;'>⚠️ Disclaimer: This tool provides AI-generated summaries for informational purposes only. 
    Always consult with a qualified legal professional for official legal advice.</p>
</div>
""", unsafe_allow_html=True)
