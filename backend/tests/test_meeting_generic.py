"""Generic meeting evidence and archived-attempt regressions; model is simulated."""
from copy import deepcopy

import pytest
from fastapi import HTTPException

from app.config import Settings
from app.meetings import advance, create_feedback, turn
from app.models import TurnCreate
from app.storage import SQLiteStore, now, uid


class AssessmentDouble:
    def __init__(self, issue=None):
        self.issue = issue
        self.calls = []

    def structured(self, user_id, course_id, operation, prompt, schema, allowed):
        self.calls.append((operation, deepcopy(prompt)))
        if operation == 'meeting_feedback':
            return {'completion': 'Reviewed the current experiment.', 'clear_points': [],
                    'knowledge_issues': [deepcopy(self.issue)] if self.issue else [],
                    'language_issues': [], 'next_steps': []}
        if operation in ('meeting_claim_check','meeting_issue_check'):
            return {'reason':'Test evidence check','has_error':True}
        if operation == 'meeting_assessment':
            return {'knowledge_issues': []}
        if operation == 'meeting_reply':
            return {'en': 'Which measurement would help check your explanation?',
                    'zh': '哪项测量能帮助检查你的解释？',
                    'source_ids': list(allowed), 'decisions': []}
        raise AssertionError(operation)


@pytest.fixture
def context(tmp_path):
    cfg = Settings(_env_file=None, cicada_ai_mode='real', cicada_storage_backend='local',
                   openai_api_key='test-only', openai_model='simulated',
                   retrieval_source_characters=2000, retrieval_max_sources=2,
                   database_path=str(tmp_path / 'records.sqlite3'), storage_path=str(tmp_path / 'files'))
    store = SQLiteStore(cfg)
    user_id = uid()
    course = store.put(user_id, 'course', {'title': 'Mechanics'})
    document = store.put(user_id, 'document', {'course_id': course['id'], 'title': 'Forces.pdf'})
    page = store.put(user_id, 'page', {'course_id': course['id'], 'document_id': document['id'],
                                     'page': 1, 'section': 'Mass and acceleration',
                                     'text': 'At fixed net force, doubling mass halves acceleration.'})
    meeting = store.put(user_id, 'meeting', {
        'course_id': course['id'], 'goal': 'Explain acceleration and mass', 'task': 'Review our experiment',
        'responsibility': 'Check measurements', 'progress': 'Measured acceleration',
        'assignment_requirements': 'Control net force.', 'shared_facts': '', 'decisions': [],
        'roles': [{'id': 'one', 'name': 'Alex', 'responsibility': 'measurement', 'style': 'asks for evidence'},
                  {'id': 'two', 'name': 'Jordan', 'responsibility': 'interpretation', 'style': 'checks alternatives'}],
        'turns': [turn('Alex', 'Angular momentum is conserved when external torque is zero.', role_id='one'),
                  turn('You', 'If mass doubles acceleration doubles at the same net force.')],
        'corrections': [], 'stage': 'progress', 'status': 'active', 'region': 'US', 'level': 'B2',
        'turn_count': 1, 'max_turns': 8, 'max_minutes': 15, 'started_at': now(),
        'paused_seconds': 0, 'reply_count': 0, 'version': 0, 'generated_mode': 'real',
    })
    return cfg, store, user_id, course, page, meeting


def knowledge_issue(page, original):
    return {'original': original, 'suggestion': 'At fixed net force, doubling mass halves acceleration.',
            'explanation': '根据课程中的合力与加速度关系修正。', 'source_ids': [page['id']], 'important': True}


@pytest.mark.parametrize('quote', ['', 'I said an invented sentence.',
                                  'Angular momentum is conserved when external torque is zero.'])
def test_report_rejects_empty_invented_or_ai_only_quote(context, quote):
    cfg, store, user_id, course, page, meeting = context
    with pytest.raises(HTTPException) as raised:
        create_feedback(store, cfg, AssessmentDouble(knowledge_issue(page, quote)), user_id, meeting)
    assert raised.value.status_code == 502
    assert store.list(user_id, 'report') == []


def test_report_rejects_unconfirmed_transcript_quote(context):
    cfg, store, user_id, course, page, meeting = context
    meeting['turns'][-1].update(transcript_id=uid(), transcript_confirmed=False)
    ai = AssessmentDouble(knowledge_issue(page, meeting['turns'][-1]['en']))
    with pytest.raises(HTTPException) as raised:
        create_feedback(store, cfg, ai, user_id, meeting)
    assert raised.value.status_code == 502
    assert ai.calls[0][1]['student_responses'] == []
    assert all(t.get('role_id') for t in ai.calls[0][1]['meeting']['turns'])


def test_report_preserves_retry_and_keeps_old_demo_verdict_out_of_prompt(context):
    cfg, store, user_id, course, page, meeting = context
    original = meeting['turns'][-1]['en']
    correction = {**knowledge_issue(page, original), 'id': uid(), 'hint_used': True,
                  'retry_text': 'At fixed net force, doubling mass halves acceleration.',
                  'retry_success': True, 'retry_mode': 'real', 'generated_mode': 'real',
                  'retry_explanation': 'This resolves the specific issue.'}
    meeting['corrections'] = [correction]
    prior = store.put(user_id, 'report', {'meeting_id': meeting['id'], 'course_id': course['id'],
                                        'generated_mode': 'demo', 'completion': 'OLD FIXED VERDICT'})
    meeting['feedback'] = prior
    ai = AssessmentDouble(knowledge_issue(page, original))
    report = create_feedback(store, cfg, ai, user_id, meeting)
    issue = report['knowledge_issues'][0]
    assert issue['retry_success'] is True and issue['hint_used'] is True
    assert issue['retry_text'] == correction['retry_text']
    assert issue['retry_mode'] == 'real' and issue['live_correction_id'] == correction['id']
    assert issue['retry_explanation'] == correction['retry_explanation']
    prompt_meeting = ai.calls[0][1]['meeting']
    assert 'feedback' not in prompt_meeting and 'corrections' not in prompt_meeting
    assert len(store.list(user_id, 'report', meeting_id=meeting['id'])) == 2
    assert store.get(user_id, 'report', prior['id']) == prior
    calls_before=len(ai.calls)
    assert create_feedback(store, cfg, ai, user_id, meeting)['id'] == report['id']
    assert len(ai.calls) == calls_before


def test_report_accepts_exact_student_subphrase(context):
    cfg, store, user_id, course, page, meeting = context
    original = 'mass doubles acceleration doubles'
    report = create_feedback(store, cfg, AssessmentDouble(knowledge_issue(page, original)), user_id, meeting)
    assert report['knowledge_issues'][0]['original'] == original


def test_each_turn_retrieves_bounded_late_passage_from_current_course(context):
    cfg, store, user_id, course, page, meeting = context
    page['text'] = ('Historical appendix containing unrelated cataloguing conventions. ' * 200
                    + 'Angular momentum conservation requires zero external torque. Rotation measurements test angular momentum.')
    page['section'] = 'Long appendix'
    store.put(user_id, 'page', page)
    other_course = store.put(user_id, 'course', {'title': 'Different course'})
    other_doc = store.put(user_id, 'document', {'course_id': other_course['id'], 'title': 'Private context.pdf'})
    other_page = store.put(user_id, 'page', {'course_id': other_course['id'], 'document_id': other_doc['id'],
        'page': 1, 'section': 'Angular momentum', 'text': 'Angular momentum and torque. NOT CURRENT COURSE.'})
    ai = AssessmentDouble()
    advance(store, cfg, ai, user_id, meeting, TurnCreate(text='I measured angular momentum and external torque.'))
    assert [operation for operation, _ in ai.calls] == ['meeting_claim_check', 'meeting_assessment', 'meeting_reply']
    for _, prompt in ai.calls:
        assert len(prompt['sources']) <= cfg.retrieval_max_sources
        assert sum(len(source['text']) for source in prompt['sources']) <= cfg.retrieval_source_characters
        assert [source['id'] for source in prompt['sources']] == [page['id']]
        assert all(source['id'] != other_page['id'] for source in prompt['sources'])
        assert prompt['sources'][0]['excerpt_start'] > 0
        assert 'zero external torque' in prompt['sources'][0]['text']


@pytest.mark.parametrize('quote', ['', '   '])
def test_live_assessment_rejects_empty_quote(context, quote):
    cfg, store, user_id, course, page, meeting = context
    class EmptyQuoteDouble(AssessmentDouble):
        def structured(self, *args, **kwargs):
            if args[2]=='meeting_assessment':
                return {'knowledge_issues':[knowledge_issue(page, quote)]}
            return super().structured(*args, **kwargs)
    with pytest.raises(HTTPException) as raised:
        advance(store,cfg,EmptyQuoteDouble(),user_id,meeting,TurnCreate(text='I measured acceleration.'))
    assert raised.value.status_code==502
    assert store.get(user_id,'meeting',meeting['id'])['corrections']==[]


def test_repeat_retains_authored_origin_after_mode_switch(context):
    cfg, store, user_id, course, page, meeting = context
    meeting['generated_mode']='demo'
    meeting['turns'][0]['generated_mode']='demo'
    original=meeting['turns'][0]['en']
    ai=AssessmentDouble()
    repeated=advance(store,cfg,ai,user_id,meeting,TurnCreate(action='repeat'))
    assert repeated['turns'][-1]['en']==original
    assert repeated['turns'][-1]['generated_mode']=='demo'
    assert not ai.calls
