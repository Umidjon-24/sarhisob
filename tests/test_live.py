from datetime import date, datetime

from sarhisob.live import LiveStore, MAX_REPLY_SECS

D = datetime(2026, 12, 15, 12, 0, 0)


def store(tmp_path):
    return LiveStore(str(tmp_path / "live.db"))


def rec(s, msg_id, user, text="salom", at=D, reply_to=None, chat=-100):
    s.record(chat_id=chat, title="10-B", user_id=user, name=f"P{user}", at=at, text=text, msg_id=msg_id, reply_to=reply_to)


def test_counts_messages_people_and_days(tmp_path):
    s = store(tmp_path)
    for i in range(3):
        rec(s, i, 1)
    rec(s, 10, 2, at=datetime(2026, 12, 16, 9))
    st = s.stats(-100, 2026)
    assert st.group == "10-B" and st.total == 4
    assert st.top_talkers == [("P1", 3), ("P2", 1)]
    assert st.busiest_day == (date(2026, 12, 15), 3)


def test_night_emoji_words(tmp_path):
    s = store(tmp_path)
    rec(s, 1, 1, "palov palov 😂", at=datetime(2026, 12, 15, 2))
    rec(s, 2, 2, "palov 😂😂 🎄")
    st = s.stats(-100, 2026)
    assert st.night_owl == ("P1", 1)
    assert st.top_emoji[0] == ("😂", 3)
    assert st.word_of_year == "palov"


def test_does_not_store_message_text(tmp_path):
    s = store(tmp_path)
    rec(s, 1, 1, "maxfiy gap bor")
    dump = "\n".join(s.conn.iterdump())
    assert "maxfiy gap" not in dump


def test_reply_average_needs_5_and_caps_outliers(tmp_path):
    s = store(tmp_path)
    rec(s, 0, 9, at=D)
    for k in range(5):
        rec(s, 1 + k, 1, at=D.replace(second=20), reply_to=0)
    rec(s, 50, 2, at=D.replace(second=5), reply_to=0)  # only 1 reply
    rec(s, 60, 3, at=datetime(2026, 12, 20), reply_to=0)
    st = s.stats(-100, 2026)
    assert st.fastest_replier == ("P1", 20.0)
    assert MAX_REPLY_SECS == 3600


def test_years_and_chats_are_separate(tmp_path):
    s = store(tmp_path)
    rec(s, 1, 1)
    rec(s, 2, 1, at=datetime(2027, 1, 1, 10))
    rec(s, 3, 1, chat=-200)
    assert s.stats(-100, 2026).total == 1
    assert s.stats(-100, 2027).total == 1
    assert s.stats(-200, 2026).total == 1


def test_name_updates_to_latest(tmp_path):
    s = store(tmp_path)
    rec(s, 1, 1)
    s.record(chat_id=-100, title="10-B", user_id=1, name="Ali New", at=D, text="x", msg_id=2, reply_to=None)
    assert s.stats(-100, 2026).top_talkers == [("Ali New", 2)]


def test_chat_lang_and_recap_flag(tmp_path):
    s = store(tmp_path)
    s.add_chat(-100, "10-B", "ru")
    assert s.chat_lang(-100) == "ru"
    s.set_chat_lang(-100, "en")
    assert s.chat_lang(-100) == "en"
    assert s.chats_needing_recap(2026, min_msgs=1) == []
    rec(s, 1, 1)
    assert s.chats_needing_recap(2026, min_msgs=1) == [-100]
    s.mark_recap_sent(-100, 2026)
    assert s.chats_needing_recap(2026, min_msgs=1) == []


def test_recent_buffer_is_pruned(tmp_path):
    s = LiveStore(str(tmp_path / "l.db"), recent_keep=10)
    for i in range(50):
        rec(s, i, 1)
    n = s.conn.execute("SELECT COUNT(*) FROM recent WHERE chat_id=-100").fetchone()[0]
    assert n <= 20
