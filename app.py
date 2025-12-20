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
    with open(audio_path, "rb") as f: 		                                                # Otwieramy plik audio w trybie binarnym
        openai_client = get_openai_client()
        transcript = openai_client.audio.transcriptions.create(
            file=f,                                   			                            # Przekazujemy plik do API
            model="whisper-1",                        		                                # Model transkrypcji Whisper-1
            response_format="verbose_json",           	                                    # Prosimy o rozbudowaną odpowiedź (z metadanymi)
            timestamp_granularities=["word"],         	                                    # Prosimy o znaczniki czasowe dla poszczególnych słów
        )
    return transcript.words                                                                 # Zwracamy listę słów wraz z czasem rozpoczęcia i zakończenia (jeśli taka jest dostępna)

def extract_fragments_to_remove(text):                                                      # Funkcja zwraca słowa z tekstu które są pomiędzy gwiazdkami **tekst**
    pattern = r'\*\*(.*?)\*\*'
    fragments = re.findall(pattern, text)
    return fragments

    ###   OPCJONALNA funkcja do znalezienia timestampów dla zaznaczonego fragmentu ###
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

def normalize_text(text):	                                                                # Definiuje funkcję normalizującą tekst - usuwa interpunkcję i zmienia na małe litery
    translator = str.maketrans('', '', string.punctuation)	                                # Tworzy mapę znaków do usunięcia (interpunkcja)
    return text.translate(translator).lower()	                                            # Zwraca tekst po usunięciu interpunkcji i zmniejszeniu liter

def find_timestamps_for_fragment(words, fragment):	                                        # Znajduje timestampy odpowiadające fragmentowi tekstu
    fragment_words = [normalize_text(w) for w in fragment.strip().split()]	                # Normalizuje i dzieli fragment na listę słów
    n = len(fragment_words)	                                                                # Liczy ilość słów w fragmencie
    for i in range(len(words) - n + 1):	                                                    # Przesuwa okno po słowach, sprawdzając dopasowanie fragmentu
        window = [normalize_text(w.word) for w in words[i:i+n]]	                            # Pobiera i normalizuje kolejne n słów
        if window == fragment_words:	                                                    # Sprawdza czy okno słów odpowiada fragmentowi
            start_time = words[i].start	                                                    # Pobiera czas startu pierwszego słowa w dopasowaniu
            end_time = words[i+n-1].end	                                                    # Pobiera czas zakończenia ostatniego słowa
            return (start_time, end_time)	                                                # Zwraca znalezione timestampy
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
        st.info("Add your OpenAI API key to use this app")                                  # Wyświetlamy informację, że trzeba podać klucz API.
        st.session_state["openai_api_key"] = st.text_input("API key", type="password")      # Pokazujemy pole tekstowe do wpisania klucza (type="password" ukrywa wpis)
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
    note_audio = audiorecorder(                                                             # audiorecorder zwraca segment z biblioteki pydub
        start_prompt='',
        stop_prompt='',
        pause_prompt='',
        start_style={'color': 'green'},
        pause_style={'color': 'grey'},
        stop_style={'color': 'red'},
        show_visualizer=True
    )
    note_audio.export("audio_note.mp3", format="mp3")                                        # zapisz notatkę głosową do pliku mp3

    # Transkrypcja notatki głosowej
    if note_audio:		                                                                    # Sprawdza, czy jest dostępne nagranie audio
        audio = BytesIO()		                                                            # Tworzy w pamięci obiekt pliku bajtowego do zapisu audio
        note_audio.export(audio, format='mp3')		                                        # Eksportuje nagranie do formatu mp3 do obiektu BytesIO
        st.session_state["note_audio_bytes"] = audio.getvalue()		                        # Zapisuje zawartość bajtową audio do sesji Streamlit
        st.audio(st.session_state["note_audio_bytes"], format='audio/mp3')		            # Wyświetla odtwarzacz audio w aplikacji Streamlit

        if st.button("Transcribe audio", key="transcribe_note_audio"):		                # Jeśli użytkownik kliknie przycisk do transkrypcji audio
            new_text = transcribe_audio(st.session_state["note_audio_bytes"])		        # Wywołuje funkcję transkrypcji na bajtach audio i zapisuje tekst
            st.session_state["note_audio_text"] = new_text		                            # Zapisuje transkrypcję do stanu sesji pod kluczem note_audio_text
            st.session_state["note_audio_text_area"] = new_text		                        # Zapisuje transkrypcję również pod kluczem używanym do edytowalnego pola tekstowego
            note_audio.export("audio_note.mp3", format="mp3")		                        # Zapisuje nagranie audio fizycznie do pliku audio_note.mp3
            words_with_timestamps = transcribe_audio_to_words("audio_note.mp3")		        # Pobiera listę słów z timestampami z pliku mp3
            st.session_state["note_audio_words"] = words_with_timestamps		            # Zapisuje listę słów z czasem do sesji
            
       
        if "note_audio_text_area" in st.session_state:                                      # Sprawdza, czy w sesji istnieje tekst transkrypcji do edycji (oryginalny lub edytowany)
            st.markdown("""  
            To remove parts from transcription please mark fragment with `**`*text*`**`  
            """)             
            st.text_area(                                                                   # Wyświetla edytowalne pole tekstowe w Streamlit
                "Audio transcription from the note",                                        # Etykieta pola tekstowego
                value=st.session_state["note_audio_text_area"],                             # Ustawia początkową wartość na tekst z sesji
                key="note_audio_text_area",                                                 # Klucz do zarządzania stanem pola w Streamlit
                height=200,                                                                 # Wysokość pola tekstowego w pikselach
            )

            #   OPCJIONALNE WYŚWIETLENIE TIMESTAMPÓW PO TRANSKRYPCJI
        #if "note_audio_words" in st.session_state:
        #    st.write("Słowa i timestampy:")
        #    for w in st.session_state["note_audio_words"]:
        #        st.write(f"{w.word} [{w.start:.2f} - {w.end:.2f}] s")
                    
            # Przycisk do wyświetlenia fragmentów do usunięcia
            if st.button('Show parts to remove', key='parts_to_remove_from_note'):          # Jeśli użytkownik kliknie przycisk pokazania fragmentów do usunięcia
                text = st.session_state.get("note_audio_text_area")                         # Pobiera aktualny tekst transkrypcji z sesji
                fragments = extract_fragments_to_remove(text)                               # Wyciąga fragmenty oznaczone do usunięcia (pomiędzy ** **)
                st.write("Fragments selected to be removed:", fragments)                    # Wyświetla te fragmenty w aplikacji

            # Dodaj przycisk do usuwania zaznaczonych fragmentów audio
            if st.button("Remove selected sections from audio", key="remove_note_audio"):   # Jeśli użytkownik kliknie przycisk do usunięcia wybranych fragmentów
                text = st.session_state.get("note_audio_text_area")                         # Pobiera aktualny tekst transkrypcji
                fragments = extract_fragments_to_remove(text)                               # Wyciąga z niego fragmenty do usunięcia
                words = st.session_state.get("note_audio_words", [])                        # Pobiera listę słów z timestampami z sesji

                # Znajdź timestampy fragmentów do usunięcia         
                timestamps_to_remove = []                                                   # Inicjuje listę do przechowywania czasów do usunięcia
                for fragment in fragments:                                                  # Dla każdego fragmentu do usunięcia
                    ts = find_timestamps_for_fragment(words, fragment)                      # Znajduje znaczniki czasowe początku i końca fragmentu
                    if ts:          
                        timestamps_to_remove.append(ts)                                     # Dodaje znalezione czasowe zakresy do listy
                    else:
                        st.warning(f"Not found: '{fragment}' in the transcription.")        # Ostrzega, jeśli fragment nie znalazł dopasowania

                if timestamps_to_remove:                                                    # Jeśli znaleziono jakieś fragmenty do wycięcia
                    from pydub import AudioSegment                                          # Importuje klasę do obsługi audio (pydub)
                    audio = AudioSegment.from_file("audio_note.mp3", format="mp3")          # Ładuje plik audio z dysku

                    # Usuń fragmenty z audio
                    segments = []                                                           # Inicjuje listę segmentów do połączenia po wycięciu
                    prev_end = 0                                                            # Zmienna śledząca koniec poprzedniego fragmentu
                    for start, end in sorted(timestamps_to_remove):                         # Iteruje po fragmentach do usunięcia, posortowanych czasowo
                        segments.append(audio[prev_end:int(start*1000)])                    # Dodaje fragment audio przed aktualnym do usunięcia
                        prev_end = int(end * 1000)                                          # Aktualizuje koniec poprzedniego fragmentu
                    segments.append(audio[prev_end:])                                       # Dodaje końcowy fragment po ostatnim usuniętym

                    new_audio = sum(segments)                                               # Łączy segmenty w jeden nowy plik audio

                    # Zapisz nowy plik
                    new_audio.export("corrected_audio_note.mp3", format="mp3")              # Eksportuje zmodyfikowane audio do pliku

                    st.success("The corrected audio has been saved as 'corrected_audio_note.mp3'.")  # Wyświetla komunikat sukcesu

                    # Odtwarzacz nowego audio
                    st.audio("corrected_audio_note.mp3", format="audio/mp3")                # Pokazuje pasek do odtwarzania nowego pliku
                
                    audio_bytesio = BytesIO()                                               # Tworzy obiekt pamieciowy BytesIO do zapisu audio w pamięci
                    new_audio.export(audio_bytesio, format="mp3")                           # Eksportuje audio do obiektu BytesIO w formacie mp3
                    audio_bytesio.seek(0)                                                   # Ustawia wskaźnik odczytu na początek bajtów

                    st.download_button(                                                     # Tworzy przycisk pobrania pliku audio
                        label="Download corrected audio_file",                              # Etykieta przycisku
                        key="corrected audio_file",
                        data=audio_bytesio,                                                 # Dane audio w pamięci do pobrania
                        file_name="corrected_audio_note.mp3",                               # Domyślna nazwa pliku do pobrania
                        mime="audio/mpeg"                                                   # Typ MIME pliku audio
                    )           
                else:
                    st.warning("No fragments found to remove.")                             # Ostrzeżenie, gdy nie znaleziono nic do usunięcia


# Wczytanie pliku audio
with col2:
    audio_file = st.file_uploader("Upload audio file", type=["mp3", "wav", "m4a", "mp4"])	# Pokazuje użytkownikowi pole do wgrania pliku audio o podanych formatach
    if audio_file is not None:																# Sprawdza, czy użytkownik wgrał plik
        st.session_state["audio_bytes"] = audio_file.read()									# Odczytuje zawartość pliku jako bajty i zapisuje w sesji
        st.audio(st.session_state["audio_bytes"])											# Wyświetla odtwarzacz audio z wgranym plikiem

        if st.button("Transcribe audio from file", key="transcribe_uploaded_audio"):		# Po kliknięciu przycisku wykonuje transkrypcję
            with open("uploaded_audio.mp3", "wb") as f:										# Otwiera (lub tworzy) plik na dysku do zapisu w trybie binarnym
                f.write(st.session_state["audio_bytes"])									# Zapisuje wgrany plik audio na dysku jako 'uploaded_audio.mp3'

            st.session_state["transcription"] = transcribe_audio(st.session_state["audio_bytes"])	# Wykonuje transkrypcję całego pliku audio na tekst i zapisuje w sesji

            words_with_timestamps = transcribe_audio_to_words("uploaded_audio.mp3")			# Pobiera listę słów wraz z timestampami wywołując funkcję na zapisanym pliku
            st.session_state["audio_file_words"] = words_with_timestamps					# Zapisuje słowa z czasem do sesji

        if "transcription" in st.session_state and st.session_state["transcription"]:		# Jeśli w sesji jest transkrypcja i nie jest pusta
            st.markdown("""  
            To remove parts from transcription please mark fragment with `**`*text*`**`  
            """)
            st.text_area(
                "Audio transcription from the file",												        # Wyświetla edytowalne pole tekstowe z transkrypcją
                value=st.session_state["transcription"],									# Ustawia jako wartość zawartość transkrypcji
                key="audio_text_area",														# Klucz do zarządzania stanem pola tekstowego
                height=200,																	# Wysokość pola tekstowego w pikselach
                disabled=False																# Pozwala na edycję tekstu
            )

            #   OPCJIONALNE WYŚWIETLENIE TIMESTAMPÓW PO TRANSKRYPCJI
        #if "audio_file_words" in st.session_state:                                         # Pokaż listę słów z timestampami
        #    st.markdown("### Słowa i timestampy z pliku audio")
        #    for w in st.session_state["audio_file_words"]:
        #        st.write(f"{w.word} [{w.start:.2f} - {w.end:.2f}] s")


            # Przyciski do obsługi usuwania fragmentów
            if st.button("Show parts to remove"):                                           # Jeśli użytkownik kliknie przycisk do pokazania fragmentów do usunięcia
                text = st.session_state.get("audio_text_area", "")                          # Pobiera tekst z edytowalnego pola transkrypcji, domyślnie pusty
                fragments = extract_fragments_to_remove(text)                               # Wyciąga fragmenty oznaczone między ** ** do usunięcia
                st.write("Fragments selected to be removed:", fragments)                    # Wyświetla znalezione fragmenty użytkownikowi

            if st.button("Remove selected sections from audio", key="remove_uploaded_audio"):   # Jeśli użytkownik kliknie przycisk usunięcia wybranych fragmentów
                text = st.session_state.get("audio_text_area", "")                          # Pobiera aktualny tekst z pola edycji
                fragments = extract_fragments_to_remove(text)                               # Wyciąga z tekstu fragmenty do usunięcia
                words = st.session_state.get("audio_file_words", [])                        # Pobiera listę słów z timestampami z sesji

                timestamps_to_remove = []                                                   # Inicjuje listę na zakresy czasowe fragmentów do usunięcia
                for fragment in fragments:                                                  # Dla każdego fragmentu
                    ts = find_timestamps_for_fragment(words, fragment)                      # Szuka znaczników czasowych fragmentu
                    if ts:              
                        timestamps_to_remove.append(ts)                                     # Dodaje zakres do listy, jeśli znaleziony
                    else:
                        st.warning(f"Not found: '{fragment}' in the transcription.")        # Ostrzega, jeśli fragment nie znaleziono

                if timestamps_to_remove:                                                    # Jeśli lista fragmentów do usunięcia nie jest pusta
                    from pydub import AudioSegment                                          # Importuje moduł do obsługi audio
                    audio = AudioSegment.from_file("uploaded_audio.mp3", format="mp3")      # Ładuje oryginalny plik audio

                    segments = []                                                           # Lista na segmenty audio, które zostaną zachowane
                    prev_end = 0                                                            # Znacznik końca poprzedniego segmentu
                    for start, end in sorted(timestamps_to_remove):                         # Iteruje przez posortowane zakresy do usunięcia
                        segments.append(audio[prev_end:int(start*1000)])                    # Dodaje segment audio przed fragmentem do usunięcia
                        prev_end = int(end*1000)                                            # Aktualizuje znacznik na koniec usuwanego fragmentu
                    segments.append(audio[prev_end:])                                       # Dodaje końcowy fragment audio po ostatnim usuwanym

                    new_audio = sum(segments)                                               # Scala segmenty w nowy plik audio
                    new_audio.export("uploaded_audio_modified.mp3", format="mp3")           # Eksportuje nowy plik audio

                    st.success("The corrected audio has been saved as 'uploaded_audio_modified.mp3'.")  # Informuje o sukcesie
                    st.audio("uploaded_audio_modified.mp3", format="audio/mp3")             # Pokazuje odtwarzacz nowego pliku
                    
                    audio_bytesio = BytesIO()                                               # Tworzy obiekt pamięciowy do zapisu audio
                    new_audio.export(audio_bytesio, format="mp3")                           # Eksportuje audio do obiektu BytesIO
                    audio_bytesio.seek(0)                                                   # Ustawia wskaźnik na początek strumienia

                    st.download_button(                                                     # Tworzy przycisk umożliwiający pobranie pliku
                        label="Download corrected audio_file",                              # Etykieta przycisku
                        key="corrected audio_file",
                        data=audio_bytesio,                                                 # Dane do pobrania (audio jako bajty)
                        file_name="uploaded_audio_modified.mp3",                            # Domyślna nazwa pliku
                        mime="audio/mpeg"                                                   # Typ MIME pliku
                    )
                else:
                    st.warning("No fragments found to remove.")                             # Ostrzega jeśli nie znaleziono nic do usunięcia

