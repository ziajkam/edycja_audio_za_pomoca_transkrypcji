from io import BytesIO
import streamlit as st
from audiorecorder import audiorecorder
from dotenv import dotenv_values
from openai import OpenAI

env = dotenv_values(".env")

AUDIO_TRANSCRIBE_MODEL = "whisper-1"

def get_openai_client():    # funkcja przechowująca klucz API 
    return OpenAI(api_key=st.session_state["openai_api_key"])

def transcribe_audio(audio_bytes):  # argument przyjmuje plik audio
    openai_client = get_openai_client() # pobrany numer api z pliku .env
    audio_file = BytesIO(audio_bytes)   # zamiana pliku audio na plik binarny w pamięci
    audio_file.name = "audio.mp3"
    transcript = openai_client.audio.transcriptions.create( #transkrypcja pliku audio na tekst z OPENAI
        file=audio_file,
        model=AUDIO_TRANSCRIBE_MODEL,
        response_format="verbose_json", # odpowiedź z transkrypcji będzie zwrócona w formacie JSON 
    )

    return transcript.text
#
# MAIN
#

st.set_page_config(page_title="Audio Notatki", layout="centered")

# OpenAI API key protection ------------------
if not st.session_state.get("openai_api_key"): # Sprawdzamy, czy w st.session_state jest klucz "openai_api_key" (czyli czy mamy już zapisany klucz API)
    if "OPENAI_API_KEY" in env: #Jeśli nie ma: Sprawdzamy, czy klucz "OPENAI_API_KEY" jest w zmiennych środowiskowych env
        st.session_state["openai_api_key"] = env["OPENAI_API_KEY"]  # Jeśli tak, zapisujemy go do st.session_state["openai_api_key"]

    else:   # Jeśli nie:
        st.info("Dodaj swój klucz API OpenAI aby móc korzystać z tej aplikacji")    # Wyświetlamy informację, że trzeba podać klucz API.
        st.session_state["openai_api_key"] = st.text_input("Klucz API", type="password")    # Pokazujemy pole tekstowe do wpisania klucza (type="password" ukrywa wpis)
        if st.session_state["openai_api_key"]:  # Jeśli użytkownik poda klucz, 
            st.rerun()  # przekierowujemy ponownie aplikację (st.rerun()), aby odświeżyć stan z nowym kluczem.

if not st.session_state.get("openai_api_key"):  # Jeśli po tych krokach nadal nie ma klucza w st.session_state, 
    st.stop()   # zatrzymujemy wykonanie aplikacji (st.stop()), żeby nie działała bez klucza API.
# --------------------------------------------

if "note_audio_bytes" not in st.session_state:
    st.session_state["note_audio_bytes"] = None

if "note_audio_text" not in st.session_state:
    st.session_state["note_audio_text"] = ""

st.title('Audio notatki')

#przycisk do nagrywania dźwięku
note_audio = audiorecorder( # audiorecorder zwraca segment z biblioteki pydub
    start_prompt='Nagraj notatkę',
    stop_prompt='zatrzymaj nagrywanie'
)   # obiekt zawierający nagranie audio w formacie WAV

if note_audio:
    audio = BytesIO() # instancja do przechowywania plików w formie bajtów, nie w pliku
    note_audio.export(audio, format='mp3') # zapisuje niefizycznie plik w postaci bajtów
    st.session_state["note_audio_bytes"] = audio.getvalue()
    st.audio(st.session_state["note_audio_bytes"], format='audio/mp3')  # tworzy bar do odtwarania pliku audio
    
    if st.button("Transkrybuj audio"):  # przycisk do wykonania funkcji transkrypcji
        st.session_state["note_audio_text"] = transcribe_audio(st.session_state["note_audio_bytes"])
        # funkcja przyjmuje jako argument wartość binarną pliku audio zawartą w sessionstate

    if st.session_state["note_audio_text"]:
        st.text_area(
            "Transkrypcja audio",
            value=st.session_state["note_audio_text"],
            disabled=True,  # opcja edycji transkrypcji nieaktywna dla tej wersji
        )