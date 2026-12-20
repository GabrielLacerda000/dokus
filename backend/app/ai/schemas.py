"""Structured outputs the LLM is asked to produce (external data, so Pydantic)."""

from typing import Literal

from pydantic import BaseModel

from app.domain.documents.schemas import (
    CommercialProposalData,
    ContractData,
    Evidence,
    InvoiceData,
)


class Classification(BaseModel):
    category: Literal["contract", "invoice", "commercial_proposal", "unknown"]


class ContractExtraction(BaseModel):
    data: ContractData
    evidence: list[Evidence] = []


class InvoiceExtraction(BaseModel):
    data: InvoiceData
    evidence: list[Evidence] = []


class CommercialProposalExtraction(BaseModel):
    data: CommercialProposalData
    evidence: list[Evidence] = []


class Summary(BaseModel):
    text: str
