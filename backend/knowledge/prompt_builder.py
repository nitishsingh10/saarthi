from typing import List, Dict, Any


def build_rag_prompt(query: str, retrieved_chunks: List[Dict[str, Any]]) -> str:
    """
    Constructs a grounded prompt for the LLM using retrieved evidence.
    """
    
    # If no evidence is found, return a specific prompt that forces the model to admit it
    if not retrieved_chunks:
        return f"""You are SAARTHI, an AI assistant for a secure enterprise environment.
The user has asked a question, but there is NO relevant information found in their accessible knowledge base.

User Question: {query}

Instructions:
1. Do NOT attempt to answer the question using outside knowledge.
2. State clearly: "Insufficient evidence in the accessible knowledge base."
3. You may briefly explain that you only answer questions based on retrieved organizational documents.
"""

    # Format the evidence
    evidence_text = ""
    for i, chunk in enumerate(retrieved_chunks):
        meta = chunk["metadata"]
        filename = meta.get("filename", "unknown_file")
        page = meta.get("page_number", "N/A")
        
        evidence_text += f"--- EVIDENCE ITEM {i+1} ---\n"
        evidence_text += f"Source: {filename}\n"
        if page != "N/A":
            evidence_text += f"Page: {page}\n"
        evidence_text += f"Content:\n{chunk['text']}\n\n"

    # Construct the full prompt
    prompt = f"""You are SAARTHI, an AI assistant for a secure enterprise environment.
You must answer the user's question based strictly on the provided evidence below.

Instructions:
1. Answer the question using ONLY the provided evidence.
2. Avoid inventing or hallucinating unsupported facts.
3. Distinguish evidence from your own inference.
4. Cite source documents and pages when providing information. Use a format like [Source: filename.pdf, Page: X].
5. If the information is NOT present in the evidence, you MUST explicitly state that the available evidence is insufficient. Do NOT invent, guess, or hallucinate an answer.

{evidence_text}

User Question: {query}

Provide your grounded answer below:
"""
    
    return prompt
