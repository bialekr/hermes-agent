"""A gateway session's agent must be built with the session's workspace folder as its cwd.

`_memory_provider_init_kwargs` hands `agent.session_cwd` to a memory provider as `cwd`, which is
how repository-scoped memory routing works (e.g. a `.hindsight/config.toml` bank inside a trusted
project) and what the subdirectory-hint tracker anchors to. The session authority built every
agent without it, so a Desktop or authority-served session reported no workspace and every
provider fell back to the process default, while its terminal still ran in the session's folder.
"""
from types import SimpleNamespace

import pytest

LAUNCH = {'model': 'm', 'provider': 'custom', 'base_url': 'http://127.0.0.1:9/v1'}


def _turn(runner, chat_id, built):
    from gateway.config import Platform
    from gateway.run_turn_runner import TurnRunner
    turn = TurnRunner.__new__(TurnRunner)
    turn._runner = runner
    source = SimpleNamespace(platform=Platform.LOCAL, chat_id=chat_id, user_id='u', user_id_alt=None,
                             user_name=None, chat_name=None, chat_type='dm', thread_id=None)
    turn._ctx = SimpleNamespace(source=source, session_key=chat_id, session_id=chat_id, user_config={},
                                message='hi', inbound_message_id=None, enabled_toolsets=[], disabled_toolsets=None,
                                AIAgent=lambda **kw: built.update(kw) or SimpleNamespace(),
                                progress_callback=None, _voice_ack_guild=[None], _native_slack_task_cards=False,
                                _hooks_ref=SimpleNamespace(loaded_hooks=[]), _status_callback_sync=None,
                                _event_callback_sync=None)
    return turn


def _runner(tmp_path):
    return SimpleNamespace(
        _provider_routing={}, _peek_session_state=lambda key: None, _prefill_messages=None, _session_db=None,
        _refresh_fallback_model=lambda: None,
        session_authority=SimpleNamespace(profile_id=str(tmp_path)))


@pytest.mark.parametrize('with_policy', [True, False], ids=['local-session', 'policy-less-source'])
def test_fresh_agent_carries_the_session_workspace_cwd(tmp_path, monkeypatch, with_policy):
    """The workspace folder of the session's frozen policy is the agent's cwd; a source without a
    policy keeps the launch default (None) instead of inventing one."""
    from gateway import session_policy
    from gateway.session_policy import build_policy
    policy = build_policy({'cwd': str(tmp_path), **LAUNCH}, {}) if with_policy else None
    monkeypatch.setattr(session_policy, 'policy_for_source', lambda runner, source: policy)
    monkeypatch.setattr('gateway.session_worker_construct.session_prefill', lambda *a, **k: None)
    built = {}
    turn = _turn(_runner(tmp_path), 'chat-1', built)
    pr = {'only': None, 'ignore': None, 'order': None, 'sort': None}
    turn._build_fresh_agent({'model': 'm', 'runtime': {'provider': 'custom'}}, 'desktop', None, 10, None, pr, False)
    assert built['cwd'] == (str(tmp_path) if with_policy else None)
