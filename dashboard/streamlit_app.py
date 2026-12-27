import httpx
import streamlit as st


st.set_page_config(
    page_title="FormSathi",
    page_icon=":material/description:",
    layout="wide",
)


def api_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def api_error(response: httpx.Response) -> RuntimeError:
    try:
        payload = response.json()
        detail = payload.get("detail", "The API returned an error")
    except (ValueError, AttributeError):
        detail = response.text or "The API returned an error"
    return RuntimeError(f"{response.status_code}: {detail}")


def upload_document(base_url: str, application_id: int, uploaded_file) -> dict:
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            uploaded_file.type or "application/pdf",
        )
    }
    response = httpx.post(
        api_url(base_url, "/documents/upload"),
        params={"application_id": application_id},
        files=files,
        timeout=90.0,
    )
    if response.is_error:
        raise api_error(response)
    return response.json()


def ask_assistant(
    base_url: str,
    application_id: int,
    question: str,
    mode: str,
) -> dict:
    response = httpx.post(
        api_url(base_url, "/agents/ask"),
        json={
            "application_id": application_id,
            "question": question,
            "mode": mode,
        },
        timeout=90.0,
    )
    if response.is_error:
        raise api_error(response)
    return response.json()


def search_official_sources(
    base_url: str,
    application_id: int,
    query: str,
    top_k: int,
) -> dict:
    response = httpx.post(
        api_url(base_url, "/research/official"),
        json={
            "application_id": application_id,
            "query": query,
            "top_k": top_k,
        },
        timeout=30.0,
    )
    if response.is_error:
        raise api_error(response)
    return response.json()


def assess_eligibility(
    base_url: str,
    application_id: int,
    conditions: list[str],
) -> dict:
    response = httpx.post(
        api_url(base_url, "/eligibility/assess"),
        json={"application_id": application_id, "conditions": conditions},
        timeout=90.0,
    )
    if response.is_error:
        raise api_error(response)
    return response.json()


def initialize_state() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("uploaded_documents", [])


initialize_state()

with st.sidebar:
    st.title("FormSathi")
    st.caption("Document-grounded government application assistant")

    api_base_url = st.text_input(
        "Backend API URL",
        value="http://127.0.0.1:8000",
        help="The FastAPI server must be running at this address.",
    )
    application_id = st.number_input(
        "Application ID",
        min_value=1,
        value=1,
        step=1,
    )
    mode_label = st.selectbox(
        "Answer mode",
        ["Documents", "Auto", "Official research"],
        help="Documents uses uploaded PDFs. Auto routes rule and notification questions to official research.",
    )
    mode = {
        "Documents": "documents",
        "Auto": "auto",
        "Official research": "official_research",
    }[mode_label]

    st.divider()
    st.subheader("Upload a document")
    uploaded_file = st.file_uploader(
        "Choose a PDF",
        type=["pdf"],
        help="Maximum size is controlled by the backend.",
    )
    if st.button(
        "Upload and index",
        icon=":material/upload_file:",
        type="primary",
        disabled=uploaded_file is None,
        width="stretch",
    ):
        try:
            with st.spinner("Extracting and indexing the PDF..."):
                result = upload_document(api_base_url, int(application_id), uploaded_file)
            st.session_state.uploaded_documents.append(result)
            st.success(
                f"Indexed {result['filename']} ({result['indexed_chunks']} chunks)."
            )
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))

    if st.session_state.uploaded_documents:
        st.caption("Documents uploaded in this session")
        for document in st.session_state.uploaded_documents:
            st.write(f":material/check_circle: {document['filename']}")

st.title("Ask about your application")
st.write(
    "Ask questions about uploaded documents. Answers are generated from retrieved "
    "document evidence."
)

assistant_tab, research_tab, eligibility_tab = st.tabs(
    ["Assistant", "Official research", "Eligibility"]
)

with assistant_tab:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("provider"):
                agent_label = message.get("agent", "assistant")
                st.caption(
                    f"Agent: {agent_label} · Provider: {message['provider']}"
                )
            if message.get("sources"):
                with st.expander("Sources"):
                    for source in message["sources"]:
                        if source.get("filename"):
                            st.write(
                                f"{source['filename']} · chunk {source['chunk_index']}"
                            )
                        elif source.get("url"):
                            st.link_button(source["title"], source["url"])

    question = st.chat_input(
        "Ask a question about your uploaded documents",
        submit_mode="disable",
    )
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            try:
                with st.spinner("Searching your documents and preparing an answer..."):
                    result = ask_assistant(
                        api_base_url,
                        int(application_id),
                        question,
                        mode,
                    )
                st.markdown(result["answer"])
                st.caption(
                    f"Agent: {result['agent']} · Provider: {result['provider']}"
                )
                with st.expander("Sources"):
                    for source in result.get("sources", []):
                        if source.get("filename"):
                            st.write(
                                f"{source['filename']} · chunk {source['chunk_index']}"
                            )
                        elif source.get("url"):
                            st.link_button(source["title"], source["url"])
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": result["answer"],
                        "agent": result["agent"],
                        "provider": result["provider"],
                        "sources": result.get("sources", []),
                    }
                )
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                message = f"I could not answer that: {error}"
                st.error(message)
                st.session_state.messages.append(
                    {"role": "assistant", "content": message}
                )

with research_tab:
    st.subheader("Search official government sources")
    st.caption("Results are restricted by the backend to HTTPS gov.in and nic.in links.")
    with st.form("official_research", border=True):
        research_query = st.text_input(
            "Research question",
            placeholder="Example: MCA examination fee rules",
        )
        research_top_k = st.slider("Number of sources", min_value=1, max_value=10, value=5)
        research_submitted = st.form_submit_button(
            "Search official sources",
            type="primary",
            icon=":material/search:",
        )

    if research_submitted:
        if len(research_query.strip()) < 3:
            st.warning("Enter at least 3 characters.")
        else:
            try:
                with st.spinner("Searching official sources..."):
                    result = search_official_sources(
                        api_base_url,
                        int(application_id),
                        research_query,
                        research_top_k,
                    )
                if not result["sources"]:
                    st.info("No matching official sources were found.")
                for source in result["sources"]:
                    with st.container(border=True):
                        st.subheader(source["title"])
                        st.link_button("Open source", source["url"])
                        if source.get("evidence"):
                            st.caption(source["evidence"])
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                st.error(str(error))

with eligibility_tab:
    st.subheader("Preliminary eligibility assessment")
    st.caption(
        "Enter one condition per line. The result is evidence-based and is not a final government decision."
    )
    with st.form("eligibility_assessment", border=True):
        conditions_text = st.text_area(
            "Conditions to check",
            placeholder=(
                "Applicant has passed the required qualifying examination\n"
                "Applicant belongs to the required category"
            ),
            height=120,
        )
        eligibility_submitted = st.form_submit_button(
            "Assess eligibility",
            type="primary",
            icon=":material/fact_check:",
        )

    if eligibility_submitted:
        conditions = [line.strip() for line in conditions_text.splitlines() if line.strip()]
        if not conditions:
            st.warning("Enter at least one condition.")
        else:
            try:
                with st.spinner("Comparing conditions with document evidence..."):
                    assessment = assess_eligibility(
                        api_base_url,
                        int(application_id),
                        conditions,
                    )
                if assessment["result"] == "eligible":
                    st.success("Assessment: eligible")
                elif assessment["result"] == "not_eligible":
                    st.error("Assessment: not eligible")
                else:
                    st.warning("Assessment: insufficient information")
                st.write(assessment["explanation"])
                with st.container(border=True):
                    st.write("Matched conditions")
                    for condition in assessment["matched_conditions"]:
                        st.write(f":material/check_circle: {condition}")
                    st.write("Missing information")
                    for condition in assessment["missing_information"]:
                        st.write(f":material/help: {condition}")
                st.caption(
                    f"Assessment ID: {assessment['assessment_id']} · Provider: {assessment['provider']}"
                )
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                st.error(str(error))
