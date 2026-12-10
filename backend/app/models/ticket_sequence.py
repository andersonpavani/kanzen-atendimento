"""Controle da numeração sequencial anual de atendimentos.

Uma linha por ano civil. O próximo número é obtido com um `INSERT ... ON CONFLICT
DO UPDATE ... RETURNING`, operação atômica no PostgreSQL: a trava da linha é
mantida até o commit da transação, o que torna a geração segura mesmo com
requisições concorrentes (nunca `MAX(number) + 1`, nunca reutilização).
"""

from sqlalchemy import BigInteger, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TicketSequence(Base):
    __tablename__ = "ticket_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(BigInteger, nullable=False)

    def __repr__(self) -> str:
        return f"<TicketSequence {self.year}={self.last_number}>"
