import re


class ChecklistAgent:
    """Deterministically compare required document names with uploaded names."""

    @staticmethod
    def normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

    def build_items(
        self,
        required_documents: list[str],
        uploaded_filenames: list[str],
    ) -> list[dict]:
        normalized_uploads = [self.normalize(name) for name in uploaded_filenames]
        items = []
        for document_name in required_documents:
            normalized_required = self.normalize(document_name)
            available = any(
                normalized_required in uploaded
                or uploaded in normalized_required
                for uploaded in normalized_uploads
            )
            items.append(
                {
                    "document_name": document_name.strip(),
                    "required": True,
                    "is_available": available,
                }
            )
        return items
