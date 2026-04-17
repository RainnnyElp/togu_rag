from app.rag_service import generate_grounded_answer, SourceCard
from app.contracts import UserProfile
from app.config import EMBED_MODEL
import logging

logging.basicConfig(level=logging.INFO)

cards = [
    SourceCard(source_id=1, url="test.docx", title="Подача_документов", snippet="Сроки подачи документов на места в рамках контрольных цифр (БЮДЖЕТ): 20 июня 2026 года – срок начала приема документов.", score=0.8, source_type="docx")
]

profile = UserProfile.UNKNOWN
try:
    res = generate_grounded_answer("до какого числа нужно подать документы?", cards, profile)
    print("Result:", res)
except Exception as e:
    print("Error:", e)
