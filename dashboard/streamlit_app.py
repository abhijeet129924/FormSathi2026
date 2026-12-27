import json
import os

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


def request_json(method: str, base_url: str, path: str, **kwargs) -> dict | list:
    timeout = kwargs.pop("timeout", 90.0)
    try:
        response = httpx.request(
            method,
            api_url(base_url, path),
            timeout=timeout,
            **kwargs,
        )
    except httpx.ConnectError as error:
        raise RuntimeError(
            f"Cannot reach the FastAPI backend at {base_url}. "
            "Start it with: uv run uvicorn app.main:app --reload"
        ) from error
    except httpx.TimeoutException as error:
        raise RuntimeError(
            "The FastAPI backend took too long to respond. Check that it is running "
            "and that the uploaded document is not too large."
        ) from error
    if response.is_error:
        raise api_error(response)
    return response.json()


def create_application(
    base_url: str,
    title: str,
    application_type: str,
    language: str,
    user_details: dict | None,
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/applications",
        json={
            "title": title,
            "application_type": application_type,
            "language": language,
            "user_details": user_details,
        },
    )


def upload_document(base_url: str, application_id: int, uploaded_file) -> dict:
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            uploaded_file.type or "application/pdf",
        )
    }
    return request_json(
        "POST",
        base_url,
        "/documents/upload",
        params={"application_id": application_id},
        files=files,
    )


def get_application_documents(base_url: str, application_id: int) -> list:
    return request_json("GET", base_url, f"/applications/{application_id}/documents")


def ask_assistant(
    base_url: str,
    application_id: int,
    question: str,
    mode: str,
    language: str,
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/agents/ask",
        json={
            "application_id": application_id,
            "question": question,
            "mode": mode,
            "language": language,
        },
    )


def search_official_sources(
    base_url: str,
    application_id: int,
    query: str,
    top_k: int,
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/research/official",
        json={
            "application_id": application_id,
            "query": query,
            "top_k": top_k,
        },
        timeout=30.0,
    )


def assess_eligibility(
    base_url: str,
    application_id: int,
    conditions: list[str],
    language: str,
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/eligibility/assess",
        json={
            "application_id": application_id,
            "conditions": conditions,
            "language": language,
        },
    )


def generate_checklist(
    base_url: str,
    application_id: int,
    required_documents: list[str],
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/checklists/generate",
        json={
            "application_id": application_id,
            "required_documents": required_documents,
        },
    )


def get_checklist(base_url: str, application_id: int) -> dict:
    return request_json("GET", base_url, f"/checklists/{application_id}")


def update_checklist_item(base_url: str, item_id: int, is_available: bool) -> dict:
    return request_json(
        "PATCH",
        base_url,
        f"/checklists/items/{item_id}",
        json={"is_available": is_available},
    )


def guide_form(
    base_url: str,
    application_id: int,
    fields: list[dict],
    answers: dict,
    language: str,
) -> dict:
    return request_json(
        "POST",
        base_url,
        "/forms/guide",
        json={
            "application_id": application_id,
            "fields": fields,
            "answers": answers,
            "language": language,
        },
    )


def discover_form_fields(base_url: str, application_id: int, language: str) -> dict:
    return request_json(
        "POST",
        base_url,
        "/forms/discover-fields",
        json={"application_id": application_id, "language": language},
    )


def create_draft(base_url: str, application_id: int, draft_data: dict) -> dict:
    return request_json(
        "POST",
        base_url,
        "/drafts",
        json={"application_id": application_id, "draft_data": draft_data},
    )


def list_drafts(base_url: str, application_id: int) -> list:
    return request_json("GET", base_url, f"/drafts/{application_id}")


def update_draft_status(base_url: str, draft_id: int, approval_status: str) -> dict:
    return request_json(
        "PATCH",
        base_url,
        f"/drafts/{draft_id}",
        json={"approval_status": approval_status},
    )


def download_draft(base_url: str, draft_id: int) -> bytes:
    response = httpx.get(
        api_url(base_url, f"/drafts/{draft_id}/download"),
        timeout=30.0,
    )
    if response.is_error:
        raise api_error(response)
    return response.content


def get_history(base_url: str, application_id: int) -> list:
    return request_json("GET", base_url, f"/applications/{application_id}/history")


def parse_field_definitions(raw_text: str) -> list[dict]:
    fields = []
    allowed_types = {"text", "email", "phone", "number", "date"}
    for line_number, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) not in (3, 4):
            raise ValueError(
                f"Field line {line_number} must be name|label|type|required."
            )
        name, label, field_type = parts[:3]
        required = len(parts) == 3 or parts[3].lower() == "required"
        if field_type not in allowed_types:
            raise ValueError(
                f"Field line {line_number} has unsupported type '{field_type}'."
            )
        fields.append(
            {
                "name": name,
                "label": label,
                "field_type": field_type,
                "required": required,
            }
        )
    if not fields:
        raise ValueError("Add at least one form field definition.")
    return fields


def initialize_state() -> None:
    if "pending_application_id" in st.session_state:
        st.session_state["application_id"] = st.session_state.pop(
            "pending_application_id"
        )
    st.session_state.setdefault("application_id", 1)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("uploaded_documents", [])
    st.session_state.setdefault("checklist", None)
    st.session_state.setdefault("last_form_result", None)
    st.session_state.setdefault("last_draft", None)
    st.session_state.setdefault(
        "field_definitions_text",
        (
            "name|Full name|text|required\n"
            "email|Email address|email|required\n"
            "phone|Mobile number|phone|required\n"
            "date_of_birth|Date of birth|date|optional"
        ),
    )


initialize_state()

with st.sidebar:
    st.title("FormSathi")
    st.caption("Document-grounded government application assistant")

    api_base_url = st.text_input(
        "Backend API URL",
        value=os.getenv("FORMSATHI_API_URL", "http://127.0.0.1:8000"),
        help="The FastAPI server must be running at this address.",
    )
    application_id = st.number_input(
        "Application ID",
        min_value=1,
        step=1,
        key="application_id",
        help="Create a new application below or enter an existing ID.",
    )

    with st.expander("Create a new application"):
        with st.form("create_application", border=False):
            new_title = st.text_input("Application title", value="My application")
            new_type = st.text_input(
                "Application type",
                value="university_exam",
                help="Examples: scholarship, certificate, college_admission.",
            )
            new_language = st.selectbox(
                "Default language",
                ["English", "Hindi", "Marathi"],
                key="new_application_language",
            )
            user_details_text = st.text_area(
                "Optional user details as JSON",
                value="{}",
                height=70,
                help="Avoid entering Aadhaar, bank details, or other unnecessary secrets.",
            )
            create_submitted = st.form_submit_button(
                "Create application",
                type="primary",
                icon=":material/add:",
            )
        if create_submitted:
            try:
                user_details = json.loads(user_details_text or "{}")
                if not isinstance(user_details, dict):
                    raise ValueError("User details must be a JSON object.")
                created = create_application(
                    api_base_url,
                    new_title,
                    new_type,
                    new_language,
                    user_details,
                )
                st.session_state.pending_application_id = created["id"]
                st.session_state.messages = []
                st.session_state.uploaded_documents = []
                st.success(f"Created application {created['id']}.")
                st.rerun()
            except (httpx.HTTPError, RuntimeError, ValueError, KeyError) as error:
                st.error(str(error))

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
    language = st.selectbox(
        "Response language",
        ["English", "Hindi", "Marathi"],
        help="The assistant will try to answer in this language.",
    )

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

st.title("Prepare your application")
st.write(
    "Upload evidence, ask grounded questions, check requirements, fill fields, "
    "and review a draft before you submit anything yourself."
)
st.caption(
    f"Working with application {int(application_id)}. FormSathi never submits an application to a government portal."
)

assistant_tab, checklist_tab, form_tab, research_tab, eligibility_tab, history_tab = st.tabs(
    [
        "Assistant",
        "Checklist",
        "Guided form",
        "Official research",
        "Eligibility",
        "History and drafts",
    ]
)

with assistant_tab:
    st.subheader("Ask about your uploaded form")
    mode_hint = {
        "documents": "Document agent: ask about instructions, fees, fields, subjects, dates, or any text found in your uploaded PDFs.",
        "auto": "Supervisor mode: document questions go to the Document agent; current rules, deadlines, and official-source questions go to the Research agent.",
        "official_research": "Research agent: ask about current rules, deadlines, notifications, official requirements, or the correct government website.",
    }[mode]
    st.info(mode_hint)
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("provider"):
                agent_label = message.get("agent", "assistant")
                st.caption(f"Agent: {agent_label} · Provider: {message['provider']}")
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
                with st.status("Searching and reviewing evidence", type="compact") as status:
                    with st.status("Retrieving application documents", type="step"):
                        result = ask_assistant(
                            api_base_url,
                            int(application_id),
                            question,
                            mode,
                            language,
                        )
                    status.update(label="Answer ready", state="complete")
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

with checklist_tab:
    st.subheader("Required-document checklist")
    st.caption(
        "Checklist agent: enter one requirement per line. It compares names with documents uploaded to this application."
    )
    with st.form("checklist_generation", border=True):
        required_documents_text = st.text_area(
            "Required documents",
            placeholder="Photo identity proof\nLatest marksheet\nAddress proof",
            height=120,
        )
        checklist_submitted = st.form_submit_button(
            "Generate checklist",
            type="primary",
            icon=":material/checklist:",
        )
    if checklist_submitted:
        required_documents = [
            line.strip()
            for line in required_documents_text.splitlines()
            if line.strip()
        ]
        if not required_documents:
            st.warning("Enter at least one required document.")
        else:
            try:
                st.session_state.checklist = generate_checklist(
                    api_base_url,
                    int(application_id),
                    required_documents,
                )
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                st.error(str(error))

    if st.button("Load saved checklist", icon=":material/refresh:"):
        try:
            st.session_state.checklist = get_checklist(
                api_base_url, int(application_id)
            )
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))

    checklist = st.session_state.checklist
    if checklist:
        st.progress(
            checklist["completion_percentage"] / 100,
            text=(
                f"{checklist['completed_items']} of {checklist['total_items']} documents available"
            ),
        )
        for item in checklist["items"]:
            label = f"{item['document_name']} ({'available' if item['is_available'] else 'missing'})"
            if st.button(
                label,
                key=f"checklist-{item['id']}",
                icon=(
                    ":material/check_circle:"
                    if item["is_available"]
                    else ":material/radio_button_unchecked:"
                ),
            ):
                try:
                    update_checklist_item(
                        api_base_url,
                        item["id"],
                        not item["is_available"],
                    )
                    st.session_state.checklist = get_checklist(
                        api_base_url, int(application_id)
                    )
                    st.rerun()
                except (httpx.HTTPError, RuntimeError, KeyError) as error:
                    st.error(str(error))

    if st.button("Show uploaded document records", icon=":material/folder:"):
        try:
            documents = get_application_documents(api_base_url, int(application_id))
            if not documents:
                st.info("No documents have been uploaded for this application.")
            for document in documents:
                st.write(
                    f":material/description: {document['filename']} · {document['extraction_status']}"
                )
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))

with form_tab:
    st.subheader("Guided form filling")
    st.caption(
        "Form assistance agent: discover or define fields, validate answers, then create a reviewable draft."
    )
    if st.button(
        "Suggest fields from uploaded form",
        icon=":material/auto_awesome:",
    ):
        try:
            discovered = discover_form_fields(
                api_base_url,
                int(application_id),
                language,
            )
            if not discovered["fields"]:
                st.info("No common field labels were found. Define the fields manually.")
            else:
                st.session_state.field_definitions_text = "\n".join(
                    "|".join(
                        [
                            field["name"],
                            field["label"],
                            field["field_type"],
                            "optional",
                        ]
                    )
                    for field in discovered["fields"]
                )
                st.success(
                    f"Suggested {len(discovered['fields'])} fields from the uploaded form."
                )
                st.rerun()
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))

    with st.form("guided_form", border=True):
        field_definitions = st.text_area(
            "Field definitions",
            key="field_definitions_text",
            height=140,
            help="Use name|label|type|required. Types: text, email, phone, number, date.",
        )
        answers_json = st.text_area(
            "Answers as JSON",
            value='{"name": "", "email": "", "phone": "", "date_of_birth": ""}',
            height=120,
            help="Only fields defined above are accepted.",
        )
        form_submitted = st.form_submit_button(
            "Validate answers",
            type="primary",
            icon=":material/assignment_turned_in:",
        )

    if form_submitted:
        try:
            fields = parse_field_definitions(field_definitions)
            answers = json.loads(answers_json or "{}")
            if not isinstance(answers, dict):
                raise ValueError("Answers must be a JSON object.")
            st.session_state.last_form_result = guide_form(
                api_base_url,
                int(application_id),
                fields,
                answers,
                language,
            )
        except (httpx.HTTPError, RuntimeError, ValueError, KeyError) as error:
            st.error(str(error))

    form_result = st.session_state.last_form_result
    if form_result:
        st.progress(
            form_result["progress_percentage"] / 100,
            text=f"{form_result['progress_percentage']}% complete",
        )
        if form_result["ready_for_draft"]:
            st.success("All defined fields passed validation.")
        else:
            if form_result["missing_fields"]:
                st.warning(
                    "Missing: "
                    + ", ".join(field["label"] for field in form_result["missing_fields"])
                )
            if form_result["invalid_fields"]:
                for field_name, message in form_result["invalid_fields"].items():
                    st.error(f"{field_name}: {message}")

        st.json(form_result["normalized_answers"])
        if form_result["ready_for_draft"] and st.button(
            "Create reviewable draft",
            type="primary",
            icon=":material/draft:",
        ):
            try:
                st.session_state.last_draft = create_draft(
                    api_base_url,
                    int(application_id),
                    form_result["normalized_answers"],
                )
                st.success(
                    f"Draft {st.session_state.last_draft['id']} created. Review it before use."
                )
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                st.error(str(error))

with research_tab:
    st.subheader("Search official government sources")
    st.caption(
        "Research agent: search current rules and requirements. Results are restricted to HTTPS gov.in and nic.in links."
    )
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
        "Eligibility agent: enter one condition per line. The decision uses conservative evidence matching; the LLM only explains it and it is not final government approval."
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
                        language,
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
                    st.write("Missing or unverified conditions")
                    for condition in assessment["missing_information"]:
                        st.write(f":material/help: {condition}")
                st.caption(
                    f"Assessment ID: {assessment['assessment_id']} · Provider: {assessment['provider']}"
                )
            except (httpx.HTTPError, RuntimeError, KeyError) as error:
                st.error(str(error))

with history_tab:
    st.subheader("Persistent application history")
    st.caption(
        "No agent runs on this page. It loads conversation messages and drafts stored in MySQL for this application."
    )
    if st.button("Load conversation history", icon=":material/history:"):
        try:
            history = get_history(api_base_url, int(application_id))
            if not history:
                st.info("No saved conversation messages yet.")
            for message in history:
                with st.chat_message(message["role"]):
                    st.write(message["content"])
                    if message.get("agent") or message.get("provider"):
                        st.caption(
                            f"Agent: {message.get('agent', 'assistant')} · Provider: {message.get('provider', 'n/a')}"
                        )
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))

    if st.button("Load saved drafts", icon=":material/drafts:"):
        try:
            drafts = list_drafts(api_base_url, int(application_id))
            if not drafts:
                st.info("No drafts have been created yet.")
            for draft in drafts:
                with st.container(border=True):
                    st.write(
                        f"Draft {draft['id']} · status: {draft['approval_status']}"
                    )
                    st.json(draft["draft_data"])
                    if draft["approval_status"] == "pending_review":
                        new_status = st.selectbox(
                            "Review status",
                            ["approved", "rejected"],
                            key=f"draft-status-{draft['id']}",
                        )
                        if st.button(
                            "Save review status",
                            key=f"draft-save-{draft['id']}",
                            icon=":material/save:",
                        ):
                            update_draft_status(
                                api_base_url,
                                draft["id"],
                                new_status,
                            )
                            st.success("Draft review status saved.")
                    try:
                        pdf_bytes = download_draft(api_base_url, draft["id"])
                        st.download_button(
                            "Download PDF draft",
                            data=pdf_bytes,
                            file_name=f"formsathi-draft-{draft['id']}.pdf",
                            mime="application/pdf",
                            key=f"draft-download-{draft['id']}",
                            icon=":material/download:",
                        )
                    except (httpx.HTTPError, RuntimeError):
                        st.caption("PDF download is temporarily unavailable.")
        except (httpx.HTTPError, RuntimeError, KeyError) as error:
            st.error(str(error))
