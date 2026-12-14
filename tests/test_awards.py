from datetime import datetime

import pytest

from sarhisob.awards import AwardsStore, VoteError, MAX_NOMS, MAX_TITLE
from sarhisob.live import LiveStore

CHAT = -100123
DEC31 = datetime(2026, 12, 31, 20, 0)


@pytest.fixture
def aw(tmp_path):
    live = LiveStore(str(tmp_path / "l.db"))
    a = AwardsStore(live.conn)
    a.setup(CHAT, host_id=1, host_name="Host", titles=["Hazilkash", "Kechikuvchi"], reveal_at=DEC31)
    for uid, name in [(2, "Ali"), (3, "Vali"), (4, "Gani")]:
        a.touch_member(CHAT, uid, name)
    return a


def noms(aw):
    return aw.nominations(CHAT)


def test_setup_is_idempotent_and_keeps_first_host(aw):
    aw.setup(CHAT, host_id=9, host_name="Other", titles=["X"], reveal_at=DEC31)
    assert aw.host_of(CHAT) == 1
    assert [n.title for n in noms(aw)] == ["Hazilkash", "Kechikuvchi"]


def test_candidates_exclude_voter_and_paginate(aw):
    cands, total = aw.candidates(CHAT, exclude=2, offset=0, limit=2)
    assert total == 3  # host + Vali + Gani
    assert len(cands) == 2 and all(uid != 2 for uid, _ in cands)


def test_vote_change_and_results(aw):
    n = noms(aw)[0]
    aw.vote(n.id, voter_id=2, candidate_id=3)
    aw.vote(n.id, voter_id=4, candidate_id=3)
    aw.vote(n.id, voter_id=1, candidate_id=2)
    aw.vote(n.id, voter_id=1, candidate_id=3)  # changes mind
    res, total = aw.results(n.id)
    assert res == [("Vali", 3)] and total == 3
    assert aw.voter_count(CHAT) == 3
    assert aw.my_votes(CHAT, 1) == {n.id: 3}


def test_vote_rules(aw):
    n = noms(aw)[0]
    with pytest.raises(VoteError):
        aw.vote(n.id, voter_id=2, candidate_id=2)  # self
    with pytest.raises(VoteError):
        aw.vote(n.id, voter_id=2, candidate_id=999)  # not a member
    aw.set_nom_status(n.id, "revealed")
    with pytest.raises(VoteError):
        aw.vote(n.id, voter_id=2, candidate_id=3)  # closed


def test_proposals_need_approval_and_limits(aw):
    pid = aw.add_nomination(CHAT, "  Stiker   qiroli  ", by=3, approved=False)
    assert [n.title for n in aw.nominations(CHAT, ("pending",))] == ["Stiker qiroli"]
    assert pid not in [n.id for n in noms(aw)]
    aw.set_nom_status(pid, "active")
    assert "Stiker qiroli" in [n.title for n in noms(aw)]
    with pytest.raises(VoteError):
        aw.add_nomination(CHAT, "x" * (MAX_TITLE + 1), by=1, approved=True)
    with pytest.raises(VoteError):
        aw.add_nomination(CHAT, "   ", by=1, approved=True)
    for i in range(MAX_NOMS - 3):
        aw.add_nomination(CHAT, f"N{i}", by=1, approved=True)
    with pytest.raises(VoteError):
        aw.add_nomination(CHAT, "one too many", by=1, approved=True)


def test_reveal_schedule(aw):
    assert aw.due_reveals(datetime(2026, 12, 31, 19, 59)) == []
    assert aw.due_reveals(DEC31) == [CHAT]
    aw.set_reveal(CHAT, None)  # manual only
    assert aw.due_reveals(DEC31) == []
    aw.set_reveal(CHAT, datetime(2026, 12, 24, 20, 0))
    assert aw.reveal_at(CHAT) == datetime(2026, 12, 24, 20, 0)
    assert aw.due_reveals(datetime(2026, 12, 25)) == [CHAT]


def test_next_unrevealed_and_all_done(aw):
    first = aw.next_unrevealed(CHAT)
    assert first.title == "Hazilkash"
    aw.set_nom_status(first.id, "revealed")
    assert aw.next_unrevealed(CHAT).title == "Kechikuvchi"
    aw.set_nom_status(aw.next_unrevealed(CHAT).id, "revealed")
    assert aw.next_unrevealed(CHAT) is None
    assert aw.due_reveals(DEC31) == []  # nothing left to reveal


def test_forget_chat(aw):
    aw.forget(CHAT)
    assert aw.host_of(CHAT) is None and noms(aw) == []


def test_nomination_belongs_to_chat(aw):
    n = noms(aw)[0]
    assert aw.nomination(n.id).chat_id == CHAT
    assert aw.nomination(99999) is None
