import requests
import os
from hashlib import md5

class DataLoader:
    def __init__(self, notes_folder: str):
        self.notes_folder = notes_folder
        os.makedirs(self.notes_folder, exist_ok=True)

    def _get_notes_markdown(self, notes_link: str) -> str | None:
        """
        Fetch the notes in markdown format from the provided link.

        Returns:
            str | None: The markdown content of the notes, or None if loading fails.
        """
        try:
            print(f"[DEBUG] Fetching notes from link: {notes_link}")
            res = requests.get(notes_link, headers={
                "Accept": "text/markdown"
            }, timeout=15)
            res.raise_for_status()
            return res.text
        except requests.RequestException as e:
            print(f"[ERROR] Error loading notes: {e}")
            return None

    def save_notes(self, notes_link: str) -> str | None:
        """
        Save the markdown content of the notes to a local file.

        Returns:
            str | None: The path to the saved file, or None if saving fails.
        """
        notes_file_path = None
        try:
            markdown_note = self._get_notes_markdown(notes_link)
            if markdown_note is None:
                raise ValueError(f"Failed to fetch notes for link: {notes_link}")
            print(f"[DEBUG] Saving notes for link: {notes_link}")
            filename = md5(notes_link.encode()).hexdigest() + ".md"
            file_path = os.path.join(self.notes_folder, filename)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(markdown_note)
            print(f"[INFO] Successfully saved notes to local file: {file_path}")
            notes_file_path = file_path
        except (OSError, ValueError) as e:
            print(f"[ERROR] Error saving notes to local file: {e}")

        return notes_file_path
