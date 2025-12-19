from io import BytesIO
import streamlit as st
from audiorecorder import audiorecorder
from dotenv import dotenv_values
from openai import OpenAI
from pydub import AudioSegment
import re
import string


env = dotenv_values(".env")

AUDIO_TRANSCRIBE_MODEL = "whisper-1"

###########
# FUNKCJE # =========================================================================== ###
###########

def get_openai_client():                                                                    # funkcja przechowująca klucz API 
    return OpenAI(api_key=st.session_state["openai_api_key"])

def transcribe_audio(audio_bytes):                                                          # argument przyjmuje plik audio
    openai_client = get_openai_client()                                                     # pobrany numer api z pliku .env
    audio_file = BytesIO(audio_bytes)                                                       # zamiana pliku audio na plik binarny w pamięci
    audio_file.name = "audio.mp3"
    transcript = openai_client.audio.transcriptions.create(                                 # transkrypcja pliku audio na tekst z OPENAI
        file=audio_file,
        model=AUDIO_TRANSCRIBE_MODEL,
        response_format="verbose_json",                                                     # odpowiedź z transkrypcji będzie zwrócona w formacie JSON 
    )
    return transcript.text

def transcribe_audio_to_words(audio_path):
    with open(audio_path, "rb") as f: 		# Otwieramy plik audio w trybie binarnym
        openai_client = get_openai_client()
        transcript = openai_client.audio.transcriptions.create(
            file=f,                                   			# Przekazujemy plik do API
            model="whisper-1",                        		# Model transkrypcji Whisper-1
            response_format="verbose_json",           	# Prosimy o rozbudowaną odpowiedź (z metadanymi)
            timestamp_granularities=["word"],         	# Prosimy o znaczniki czasowe dla poszczególnych słów
        )

    # Zwracamy listę słów wraz z czasem rozpoczęcia i zakończenia (jeśli taka jest dostępna)
    return transcript.words

def extract_fragments_to_remove(text):                  # Funkcja zwraca słowa z tekstu które są pomiędzy gwiazdkami **tekst**
    pattern = r'\*\*(.*?)\*\*'
    fragments = re.findall(pattern, text)
    return fragments

    # funkcja do znalezienia timestampów dla fragmentu
#def find_timestamps_for_fragment(words, fragment):
#    fragment_words = fragment.strip().split()
#    n = len(fragment_words)
#    for i in range(len(words) - n + 1):
#        window = [w.word for w in words[i:i+n]]
#        if window == fragment_words:
#            start_time = words[i].start
#            end_time = words[i+n-1].end
#            return (start_time, end_time)
#    return None

def normalize_text(text):
    # usuń interpunkcję i zamień na małe litery
    translator = str.maketrans('', '', string.punctuation)
    return text.translate(translator).lower()

def find_timestamps_for_fragment(words, fragment):
    fragment_words = [normalize_text(w) for w in fragment.strip().split()]
    n = len(fragment_words)
    for i in range(len(words) - n + 1):
        window = [normalize_text(w.word) for w in words[i:i+n]]
        if window == fragment_words:
            start_time = words[i].start
            end_time = words[i+n-1].end
            return (start_time, end_time)
    return None

### ======================================================================# FUNKCJE - END #

########
# MAIN # ============================================================================== ###
########

st.set_page_config(page_title="Audio transcription", layout="centered")

# OpenAI API key protection # ----------------------------------------------------------- #
if not st.session_state.get("openai_api_key"):                                              # Sprawdzamy, czy w st.session_state jest klucz "openai_api_key" (czyli czy mamy już zapisany klucz API)
    if "OPENAI_API_KEY" in env:                                                             # Jeśli nie ma: Sprawdzamy, czy klucz "OPENAI_API_KEY" jest w zmiennych środowiskowych env
        st.session_state["openai_api_key"] = env["OPENAI_API_KEY"]                          # Jeśli tak, zapisujemy go do st.session_state["openai_api_key"]

    else:                                                                                   # Jeśli nie:
        st.info("Dodaj swój klucz API OpenAI aby móc korzystać z tej aplikacji")            # Wyświetlamy informację, że trzeba podać klucz API.
        st.session_state["openai_api_key"] = st.text_input("Klucz API", type="password")    # Pokazujemy pole tekstowe do wpisania klucza (type="password" ukrywa wpis)
        if st.session_state["openai_api_key"]:                                              # Jeśli użytkownik poda klucz, 
            st.rerun()                                                                      # przekierowujemy ponownie aplikację (st.rerun()), aby odświeżyć stan z nowym kluczem.

if not st.session_state.get("openai_api_key"):                                              # Jeśli po tych krokach nadal nie ma klucza w st.session_state, 
    st.stop()                                                                               # zatrzymujemy wykonanie aplikacji (st.stop()), żeby nie działała bez klucza API.
# ----------------------------------------------------------------------------------------#

# Session state # ----------------------------------------------------------------------- #
if "note_audio_bytes" not in st.session_state:
    st.session_state["note_audio_bytes"] = None

if "note_audio_text" not in st.session_state:
    st.session_state["note_audio_text"] = ""

if "audio_bytes" not in st.session_state:
    st.session_state["audio_bytes"] = None

if "transcription" not in st.session_state:
    st.session_state["transcription"] = ""
# ----------------------------------------------------------------------------------------#

# Title
st.title('Audio transcription')


st.text('Record or upload an audio.')

col1, col2 = st.columns(2, vertical_alignment='top',border=False)

# Przycisk do notatki głosowej
with col1:
    note_audio = audiorecorder(                                                                 # audiorecorder zwraca segment z biblioteki pydub
        start_prompt='',
        stop_prompt='',
        pause_prompt='',
        start_style={'color': 'green'},
        pause_style={'color': 'grey'},
        stop_style={'color': 'red'},
        show_visualizer=True
    )
    note_audio.export("notatka.mp3", format="mp3")                                              # zapisz notatkę głosową do pliku mp3

    # Transkrypcja notatki głosowej
    if note_audio:
        audio = BytesIO()
        note_audio.export(audio, format='mp3')
        st.session_state["note_audio_bytes"] = audio.getvalue()
        st.audio(st.session_state["note_audio_bytes"], format='audio/mp3')

        if st.button("Transkrybuj audio"):
            new_text = transcribe_audio(st.session_state["note_audio_bytes"])
            st.session_state["note_audio_text"] = new_text
            st.session_state["note_audio_text_area"] = new_text
            note_audio.export("notatka.mp3", format="mp3")  # upewnij się, że plik istnieje
            words_with_timestamps = transcribe_audio_to_words("notatka.mp3")
            st.session_state["note_audio_words"] = words_with_timestamps

        # Text area pokazujemy jeśli mamy w sesji jakikolwiek tekst (oryginalny lub edytowany)
        if "note_audio_text_area" in st.session_state:
            st.text_area(
                "Transkrypcja audio z notatki",
                value=st.session_state["note_audio_text_area"],
                key="note_audio_text_area",
                height=200,
            )
        #if "note_audio_words" in st.session_state:
        #    st.write("Słowa i timestampy:")
        #    for w in st.session_state["note_audio_words"]:
        #        st.write(f"{w.word} [{w.start:.2f} - {w.end:.2f}] s")
                    
            # Przycisk do wyświetlenia fragmentów do usunięcia
            if st.button('Pokaż fragmenty do usunięcia'):
                text = st.session_state.get("note_audio_text_area")
                fragments = extract_fragments_to_remove(text)
                st.write("Fragmenty oznaczone do usunięcia:", fragments)

            # Dodaj przycisk do usuwania zaznaczonych fragmentów audio
            if st.button("Usuń zaznaczone fragmenty z audio"):
                text = st.session_state.get("note_audio_text_area")
                fragments = extract_fragments_to_remove(text)
                words = st.session_state.get("note_audio_words", [])

                # Znajdź timestampy fragmentów do usunięcia
                timestamps_to_remove = []
                for fragment in fragments:
                    ts = find_timestamps_for_fragment(words, fragment)
                    if ts:
                        timestamps_to_remove.append(ts)
                    else:
                        st.warning(f"Nie znaleziono fragmentu: '{fragment}' w transkrypcji słów.")

                if timestamps_to_remove:
                    # Załaduj audio z pliku
                    from pydub import AudioSegment
                    audio = AudioSegment.from_file("notatka.mp3", format="mp3")

                    # Usuń fragmenty z audio
                    segments = []
                    prev_end = 0
                    for start, end in sorted(timestamps_to_remove):
                        segments.append(audio[prev_end:int(start*1000)])
                        prev_end = int(end*1000)
                    segments.append(audio[prev_end:])

                    new_audio = sum(segments)

                    # Zapisz nowy plik
                    new_audio.export("notatka_poprawiona.mp3", format="mp3")

                    st.success("Poprawione audio zostało zapisane jako 'notatka_poprawiona.mp3'.")

                    # Odtwarzacz nowego audio
                    st.audio("notatka_poprawiona.mp3", format="audio/mp3")
                else:
                    st.warning("Nie znaleziono żadnych fragmentów do usunięcia.")

# Wczytanie pliku audio
with col2:
    audio_file = st.file_uploader("Wgraj plik audio", type=["mp3", "wav", "m4a", "mp4"])
    if audio_file is not None:
        st.session_state["audio_bytes"] = audio_file.read()
        st.audio(st.session_state["audio_bytes"])

        if st.button("Transkrybuj audio z pliku"):
            # Zapisz wgrany plik do dysku, żeby użyć w transkrypcji ze słowami i timestampami
            with open("uploaded_audio.mp3", "wb") as f:
                f.write(st.session_state["audio_bytes"])

            # Transkrypcja całego pliku na tekst
            st.session_state["transcription"] = transcribe_audio(st.session_state["audio_bytes"])

            # Transkrypcja słów z czasem
            words_with_timestamps = transcribe_audio_to_words("uploaded_audio.mp3")
            st.session_state["audio_file_words"] = words_with_timestamps

        # Wyświetl edytowalną transkrypcję, jeśli jest
        if "transcription" in st.session_state and st.session_state["transcription"]:
            st.text_area(
                "Transkrypcja audio z pliku",
                value=st.session_state["transcription"],
                key="audio_text_area",
                height=200,
                disabled=False
            )

        ## Pokaż listę słów z timestampami
        #if "audio_file_words" in st.session_state:
        #    st.markdown("### Słowa i timestampy z pliku audio")
        #    for w in st.session_state["audio_file_words"]:
        #        st.write(f"{w.word} [{w.start:.2f} - {w.end:.2f}] s")

        # Przyciski do obsługi usuwania fragmentów
        if st.button("Pokaż fragmenty do usunięcia z pliku"):
            text = st.session_state.get("audio_text_area", "")
            fragments = extract_fragments_to_remove(text)
            st.write("Fragmenty oznaczone do usunięcia:", fragments)

        if st.button("Usuń zaznaczone fragmenty z pliku audio"):
            text = st.session_state.get("audio_text_area", "")
            fragments = extract_fragments_to_remove(text)
            words = st.session_state.get("audio_file_words", [])

            timestamps_to_remove = []
            for fragment in fragments:
                ts = find_timestamps_for_fragment(words, fragment)
                if ts:
                    timestamps_to_remove.append(ts)
                else:
                    st.warning(f"Nie znaleziono fragmentu: '{fragment}' w transkrypcji słów.")

            if timestamps_to_remove:
                from pydub import AudioSegment
                audio = AudioSegment.from_file("uploaded_audio.mp3", format="mp3")

                segments = []
                prev_end = 0
                for start, end in sorted(timestamps_to_remove):
                    segments.append(audio[prev_end:int(start*1000)])
                    prev_end = int(end*1000)
                segments.append(audio[prev_end:])

                new_audio = sum(segments)
                new_audio.export("uploaded_audio_modified.mp3", format="mp3")

                st.success("Poprawione audio zostało zapisane jako 'uploaded_audio_modified.mp3'.")
                st.audio("uploaded_audio_modified.mp3", format="audio/mp3")
            else:
                st.warning("Nie znaleziono żadnych fragmentów do usunięcia.")