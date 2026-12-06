import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


def check_api_health() -> tuple[bool, str]:
    try:
        with urlopen(f"{API_BASE_URL}/health", timeout=5) as response:
            payload = json.load(response)
    except TimeoutError:
        return False, "A API não respondeu dentro do tempo limite."
    except HTTPError as error:
        return False, f"A API respondeu com o status HTTP {error.code}."
    except URLError as error:
        return False, f"Não foi possível conectar à API: {error.reason}"
    except json.JSONDecodeError:
        return False, "A API retornou uma resposta JSON inválida."

    if not isinstance(payload, dict) or payload.get("status") != "ok":
        return False, "A API respondeu, mas não confirmou o estado esperado."

    return True, "API disponível."


st.set_page_config(
    page_title="Risco de Crédito",
    page_icon="📊",
    layout="wide",
)

st.title("Inteligência de risco de crédito")
st.caption("Interface Streamlit conectada ao backend FastAPI.")

is_api_healthy, api_message = check_api_health()
status_column, documentation_column = st.columns(2)

with status_column:
    st.subheader("Status do backend")
    if is_api_healthy:
        st.success(api_message)
    else:
        st.error(api_message)

with documentation_column:
    st.subheader("Documentação")
    st.markdown("[Abrir documentação da API](http://localhost:8000/docs)")

st.divider()
st.subheader("Análise de crédito")
st.info(
    "A análise ainda não está disponível na interface. "
    "Ela será conectada quando o backend expuser os endpoints de consulta "
    "ao PostgreSQL, ao modelo LightGBM e às políticas indexadas no Qdrant."
)
