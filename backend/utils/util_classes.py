
from abc import ABC, abstractmethod
from dotenv import load_dotenv
import os
load_dotenv()

class EmailSender(ABC):

    source_email = os.getenv("GOOGLE_EMAIL_USER")
    google_email_password = os.getenv("GOOGLE_EMAIL_PASSWORD")

    @abstractmethod
    def __init__(self, subject: str, message_plain: str, message_html: str):
       pass

    @abstractmethod
    async def send_email(self, destination_email: str):
        pass
