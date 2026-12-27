import re
from datetime import date

from app.rag.vector_store import search_documents
from app.schemas.forms import (
    FormDiscoverResponse,
    FormFieldDefinition,
    FormGuideResponse,
)


DISCOVERABLE_FIELDS = (
    ("name", "Full name", "text", (r"name of the applicant", r"\bfull name\b")),
    ("email", "Email address", "email", (r"email",)),
    ("phone", "Mobile number", "phone", (r"contact number", r"mobile", r"phone")),
    ("address", "Address", "text", (r"address",)),
    ("date_of_birth", "Date of birth", "date", (r"date of birth", r"\bdob\b")),
    ("gender", "Gender", "text", (r"gender",)),
    ("category", "Category", "text", (r"category",)),
    ("prn", "PRN", "number", (r"\bprn\b",)),
    ("eligibility_number", "Eligibility number", "number", (r"eligibility no",)),
)


class FormAssistanceAgent:
    """Validate guided form answers without submitting anything externally."""

    def discover_fields(
        self,
        application_id: int,
        language: str,
    ) -> FormDiscoverResponse:
        results = search_documents(
            query="application form fields name address email contact date category",
            application_id=application_id,
            top_k=5,
        )
        documents = results.get("documents", [[]])[0] or []
        metadatas = results.get("metadatas", [[]])[0] or []
        evidence = "\n".join(str(document).lower() for document in documents)
        fields = []
        for name, label, field_type, patterns in DISCOVERABLE_FIELDS:
            if any(re.search(pattern, evidence, re.IGNORECASE) for pattern in patterns):
                fields.append(
                    FormFieldDefinition(
                        name=name,
                        label=label,
                        field_type=field_type,
                        required=False,
                    )
                )
        source_filenames = sorted(
            {
                str(metadata.get("filename"))
                for metadata in metadatas
                if metadata.get("filename")
            }
        )
        return FormDiscoverResponse(
            application_id=application_id,
            language=language,
            fields=fields,
            source_filenames=source_filenames,
        )

    def guide(
        self,
        application_id: int,
        fields: list[FormFieldDefinition],
        answers: dict,
        language: str,
    ) -> FormGuideResponse:
        known_fields = {field.name for field in fields}
        normalized = {
            key: value.strip() if isinstance(value, str) else value
            for key, value in answers.items()
            if key in known_fields
            if value is not None
        }
        missing: list[FormFieldDefinition] = []
        invalid: dict[str, str] = {}

        for field in fields:
            value = normalized.get(field.name)
            if field.required and (value is None or value == ""):
                missing.append(field)
                continue
            if value in (None, ""):
                continue
            if field.field_type == "email" and not re.fullmatch(
                r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", str(value)
            ):
                invalid[field.name] = "Enter a valid email address."
            elif field.field_type == "phone" and not re.fullmatch(
                r"[6-9]\d{9}", str(value)
            ):
                invalid[field.name] = "Enter a valid 10-digit Indian phone number."
            elif field.field_type == "number":
                try:
                    float(value)
                except (TypeError, ValueError):
                    invalid[field.name] = "Enter a numeric value."
            elif field.field_type == "date":
                try:
                    date.fromisoformat(str(value))
                except ValueError:
                    invalid[field.name] = "Enter a date in YYYY-MM-DD format."

        completed = len(fields) - len(missing) - len(invalid)
        progress = round((completed / len(fields)) * 100, 2) if fields else 0.0
        return FormGuideResponse(
            application_id=application_id,
            language=language,
            normalized_answers=normalized,
            missing_fields=missing,
            invalid_fields=invalid,
            next_field=missing[0] if missing else None,
            progress_percentage=progress,
            ready_for_draft=not missing and not invalid,
        )
