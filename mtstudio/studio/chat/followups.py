"""Follow-up suggestions after an answer: two or three next questions the Chat can answer, chosen from what the turn did.

No model call: the suggestions come from the tools the turn used and how they ended, so they are free, instant and always something the
Chat's tools can do. A question already asked in the conversation is not suggested again."""
import re

MAX = 3


def _asked(history, question):
    said = [question, *(turn.get('question') or '' for turn in history or [])]
    return {re.sub(r'\W+', ' ', text).strip().lower() for text in said}


def _skills(observations):
    """The tools that ran, each with whether it worked."""
    worked = {}
    for item in observations or []:
        result = item.get('result') or {}
        ok = 'error' not in result and result.get('ok', True) is not False
        worked[item.get('skill') or ''] = worked.get(item.get('skill') or '', False) or ok
    return worked


def follow_ups(question, observations, reply='', history=None, documents=False, picture=False):
    """Up to three next questions for this answer. Empty when the answer's own card already offers the next step."""
    if picture or not (reply or '').strip():
        return []
    ran = _skills(observations)
    if {'understand_request', 'plan_part', 'propose_optimisation'} & set(ran):
        return []   # the request, plan and study cards carry their own next steps (answer the questions, build, run)
    if documents or any(name.startswith('doc_') for name in ran):
        options = ['Which page says that?', 'Does the open model meet it?', 'What else does the document require?']
    elif 'propose_edit' in ran and ran['propose_edit']:
        options = ['Show me the change from the front', 'How heavy is it now?', 'Make the new sizes parameters']
    elif 'propose_edit' in ran:
        options = ['Try a simpler way to make that change', 'What stopped the change from working?']
    elif any(name.startswith('view_') for name in ran):
        options = ['Look at it from the side', 'Look inside with a section through the middle', 'How heavy is it?']
    elif 'measure' in ran:
        options = ['How heavy is it?', 'Which faces are cylindrical?', 'Look at it from the front']
    elif 'evaluate_model' in ran:
        options = ['Which part is the heaviest?', 'How could I make it lighter?', 'Where is the centre of mass?']
    elif {'find_producers', 'match_group', 'plan_construction', 'clarify_geometry', 'trace_geometry_completion'} & set(ran):
        return []   # these answers are worked through on their own cards
    else:
        options = ['Which parameters control its size?', 'How heavy is it?', 'Look at it from the front']
    asked = _asked(history, question)
    return [text for text in options if re.sub(r'\W+', ' ', text).strip().lower() not in asked][:MAX]
