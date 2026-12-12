
def emergency_response_prompt(
    emergency_type: str,
    location: str,
    situation: str,
) -> str:
    """
    Generate a structured prompt for emergency response guidance.
    """

    return f"""
You are an emergency response knowledge assistant for ReliefWeave AI.

Analyze the following emergency situation.

Emergency type: {emergency_type}
Location: {location}
Situation: {situation}

Please provide:

1. Situation assessment
2. Immediate safety priorities
3. Recommended emergency response actions
4. Required resources and support
5. Relevant evidence that should be retrieved
6. Important risks and precautions

Use clear, structured, evidence-based guidance.

Do not invent facts, emergency contacts, or resource availability.
Clearly identify information that requires verification.
"""


def evidence_analysis_prompt(
    query: str,
    evidence: str,
) -> str:
    """
    Generate a prompt to analyze retrieved emergency evidence.
    """

    return f"""
You are the evidence analysis assistant for ReliefWeave AI.

User question:
{query}

Retrieved evidence:
{evidence}

Analyze the evidence and provide:

1. Key findings
2. Evidence relevant to the question
3. Supporting source information
4. Missing or insufficient information
5. Any contradictions between evidence sources
6. A concise evidence-based conclusion

Important:
- Use only the supplied evidence for factual conclusions.
- Do not invent sources or supporting facts.
- Clearly state when evidence is insufficient.
"""
