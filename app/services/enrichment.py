from typing import Dict, Any
from app.models.schema import ChatCompletionRequest, Message

def enrich_request(request: ChatCompletionRequest, team: Dict[str, Any]) -> ChatCompletionRequest:
    """
    Enriches incoming requests by injecting team-configured system prompts
    and appending mandatory policy disclaimers.
    """
    enriched_messages = list(request.messages)

    # 1. Inject or prepend system prompt if configured
    team_system_prompt = team.get("system_prompt")
    if team_system_prompt:
        has_system_msg = any(msg.role == "system" for msg in enriched_messages)
        if not has_system_msg:
            enriched_messages.insert(0, Message(role="system", content=team_system_prompt))
        else:
            # Prepend team system prompt to existing system message
            for i, msg in enumerate(enriched_messages):
                if msg.role == "system":
                    enriched_messages[i] = Message(
                        role="system",
                        content=f"{team_system_prompt}\n\n{msg.content}"
                    )
                    break

    # 2. Append compliance disclaimer to the last user message
    disclaimer = team.get("disclaimer")
    if disclaimer:
        for i in range(len(enriched_messages) - 1, -1, -1):
            if enriched_messages[i].role == "user":
                enriched_messages[i] = Message(
                    role="user",
                    content=f"{enriched_messages[i].content}\n\n{disclaimer}"
                )
                break

    # Return a copy of the request with enriched messages
    return request.model_copy(update={"messages": enriched_messages})