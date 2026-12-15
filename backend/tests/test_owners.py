import uuid
from app.models.owner import Owner


async def test_owner_model_persists(db):
    owner = Owner(first_name="John", last_name="Smith", phone_number="+15551234567")
    db.add(owner)
    await db.flush()
    await db.refresh(owner)
    assert isinstance(owner.id, uuid.UUID)
    assert owner.first_name == "John"
    assert owner.last_name == "Smith"
    assert owner.phone_number == "+15551234567"
    assert owner.heads_up_sent_at is None
    assert owner.created_at is not None


async def test_owner_unique_first_last_phone(db):
    from sqlalchemy.exc import IntegrityError
    db.add(Owner(first_name="Jane", last_name="Doe", phone_number="+15550001111"))
    await db.flush()
    db.add(Owner(first_name="Jane", last_name="Doe", phone_number="+15550001111"))
    try:
        await db.flush()
        assert False, "should have raised IntegrityError"
    except IntegrityError:
        await db.rollback()


from datetime import date
from app.models.disc import Disc


async def test_disc_has_owner_relationship(db):
    owner = Owner(first_name="Ada", last_name="", phone_number="+15559990000")
    db.add(owner)
    await db.flush()
    disc = Disc(
        manufacturer="Innova",
        name="Destroyer",
        colors=["red"],
        input_date=date(2026, 4, 1),
        owner_id=owner.id,
    )
    db.add(disc)
    await db.flush()
    await db.refresh(disc)
    assert disc.owner_id == owner.id
    assert disc.owner.name == "Ada"


async def test_disc_owner_id_nullable(db):
    disc = Disc(
        manufacturer="Innova",
        name="Wraith",
        colors=["blue"],
        input_date=date(2026, 4, 1),
    )
    db.add(disc)
    await db.flush()
    await db.refresh(disc)
    assert disc.owner_id is None


from app.repositories.owner import OwnerRepository


async def test_repo_mark_welcome_sent(db):
    repo = OwnerRepository(db)
    owner = await repo.resolve_or_create(first_name="W", last_name="", phone_number="+15554440000")
    await db.commit()
    assert owner.welcome_sent_at is None
    await repo.mark_welcome_sent(owner)
    await db.commit()
    await db.refresh(owner)
    assert owner.welcome_sent_at is not None


async def test_repo_resolve_creates_new_owner(db):
    repo = OwnerRepository(db)
    owner = await repo.resolve_or_create(first_name="Jill", last_name="", phone_number="+15551111111")
    assert owner.id is not None
    assert owner.heads_up_sent_at is None
    await db.commit()


async def test_repo_resolve_returns_existing_owner(db):
    repo = OwnerRepository(db)
    first = await repo.resolve_or_create(first_name="Jack", last_name="", phone_number="+15552222222")
    await db.commit()
    second = await repo.resolve_or_create(first_name="Jack", last_name="", phone_number="+15552222222")
    assert first.id == second.id


async def test_repo_get_by_phones(db):
    repo = OwnerRepository(db)
    a = await repo.resolve_or_create(first_name="A", last_name="", phone_number="+15553333333")
    b = await repo.resolve_or_create(first_name="B", last_name="", phone_number="+15553333333")
    await repo.resolve_or_create(first_name="C", last_name="", phone_number="+15559999999")
    await db.commit()
    owners = await repo.list_by_phones(["+15553333333"])
    assert {o.id for o in owners} == {a.id, b.id}


async def test_repo_mark_heads_up_sent(db):
    repo = OwnerRepository(db)
    owner = await repo.resolve_or_create(first_name="D", last_name="", phone_number="+15554444444")
    await db.commit()
    assert owner.heads_up_sent_at is None
    await repo.mark_heads_up_sent(owner)
    await db.commit()
    await db.refresh(owner)
    assert owner.heads_up_sent_at is not None


from app.schemas.disc import DiscOut


async def test_resolve_or_create_null_phone(db):
    from app.repositories.owner import OwnerRepository
    repo = OwnerRepository(db)
    owner = await repo.resolve_or_create(first_name="No", last_name="Phone", phone_number=None)
    assert owner.id is not None
    assert owner.phone_number is None
    # second call with same null-phone identity returns the same row
    again = await repo.resolve_or_create(first_name="No", last_name="Phone", phone_number=None)
    assert again.id == owner.id


async def test_disc_out_embeds_owner(db):
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from datetime import date
    disc_repo = DiscRepository(db)
    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Eva", last_name="", phone_number="+15555555555"
    )
    disc = await disc_repo.create(
        manufacturer="MVP", name="Wave", colors=["green"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    await db.commit()
    disc = await disc_repo.get_by_id(disc.id)
    out = DiscOut.model_validate(disc)
    assert out.owner is not None
    assert out.owner.first_name == "Eva"
    assert out.owner.last_name == ""
    assert out.owner.phone_number == "+15555555555"


async def test_disc_repo_create_with_owner_id(db):
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from datetime import date
    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Fred", last_name="", phone_number="+15556666666"
    )
    disc = await DiscRepository(db).create(
        manufacturer="Discraft", name="Buzzz", colors=["yellow"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    await db.commit()
    assert disc.owner_id == owner.id


async def test_disc_repo_list_by_owner_ids(db):
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from datetime import date
    repo = DiscRepository(db)
    o1 = await OwnerRepository(db).resolve_or_create(first_name="G", last_name="", phone_number="+15557000001")
    o2 = await OwnerRepository(db).resolve_or_create(first_name="H", last_name="", phone_number="+15557000002")
    d1 = await repo.create(manufacturer="m", name="n", colors=["c"],
                           input_date=date(2026,4,1), owner_id=o1.id)
    d2 = await repo.create(manufacturer="m", name="n", colors=["c"],
                           input_date=date(2026,4,1), owner_id=o2.id, is_found=False)
    await db.commit()
    found = await repo.list_found_by_owner_ids([o1.id, o2.id])
    wish = await repo.list_wishlist_by_owner_ids([o1.id, o2.id])
    assert {d.id for d in found} == {d1.id}
    assert {d.id for d in wish} == {d2.id}


from sqlalchemy import select
from app.models.pickup_event import SMSJob


async def test_heads_up_enqueued_on_first_found_disc(db):
    import types
    from app.services.heads_up import maybe_enqueue_heads_up
    from app.repositories.owner import OwnerRepository

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Iris", last_name="", phone_number="+15558000001"
    )
    await db.commit()

    disc = types.SimpleNamespace(is_found=True, manufacturer="Innova", name="Destroyer", colors=["red"])
    sent = await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    await db.commit()
    assert sent is True

    jobs = (await db.execute(select(SMSJob).where(SMSJob.phone_number == owner.phone_number))).scalars().all()
    assert len(jobs) == 1
    assert "North Landing Disc Return" in jobs[0].message
    assert "Innova Destroyer (red)" in jobs[0].message


async def test_heads_up_greets_there_when_name_blank(db):
    import types
    from app.services.heads_up import maybe_enqueue_heads_up
    from app.repositories.owner import OwnerRepository

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="", last_name="", phone_number="+15558000099"
    )
    await db.commit()

    disc = types.SimpleNamespace(is_found=True, manufacturer="Innova", name="Destroyer", colors=["red"])
    await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    await db.commit()

    jobs = (await db.execute(select(SMSJob).where(SMSJob.phone_number == owner.phone_number))).scalars().all()
    assert len(jobs) == 1
    # No name on file — fall back to a generic greeting, no dangling "Hi ,".
    assert jobs[0].message.startswith("Hi there, this is North Landing")


async def test_heads_up_enqueued_per_found_disc(db):
    import types
    from app.services.heads_up import maybe_enqueue_heads_up
    from app.repositories.owner import OwnerRepository
    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Jay", last_name="", phone_number="+15558000002"
    )
    await db.commit()
    disc = types.SimpleNamespace(is_found=True, manufacturer="Innova", name="Destroyer", colors=["red"])
    await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    await db.commit()
    sent_again = await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    await db.commit()
    assert sent_again is True
    jobs = (await db.execute(select(SMSJob).where(SMSJob.phone_number == owner.phone_number))).scalars().all()
    assert len(jobs) == 2


async def test_heads_up_not_enqueued_for_wishlist(db):
    import types
    from app.services.heads_up import maybe_enqueue_heads_up
    from app.repositories.owner import OwnerRepository
    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Kay", last_name="", phone_number="+15558000003"
    )
    await db.commit()
    disc = types.SimpleNamespace(is_found=False, manufacturer="Innova", name="Destroyer", colors=["red"])
    sent = await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    await db.commit()
    assert sent is False
    await db.refresh(owner)
    assert owner.heads_up_sent_at is None


async def test_notification_groups_by_owner(db):
    from datetime import date, datetime, timezone
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from app.repositories.pickup_event import PickupEventRepository
    from app.services.notification import enqueue_pickup_notifications
    from app.models.pickup_event import SMSJob
    from sqlalchemy import select

    o1 = await OwnerRepository(db).resolve_or_create(
        first_name="Leo", last_name="", phone_number="+15559000001"
    )
    o2 = await OwnerRepository(db).resolve_or_create(
        first_name="Mia", last_name="", phone_number="+15559000002"
    )
    disc_repo = DiscRepository(db)
    await disc_repo.create(manufacturer="i", name="n", colors=["r"],
                           input_date=date(2026,4,1), owner_id=o1.id)
    await disc_repo.create(manufacturer="i", name="n", colors=["g"],
                           input_date=date(2026,4,1), owner_id=o1.id)
    await disc_repo.create(manufacturer="d", name="b", colors=["y"],
                           input_date=date(2026,4,1), owner_id=o2.id)
    event = await PickupEventRepository(db).create_event(
        start_at=datetime(2026, 5, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 5, 1, 22, 0, tzinfo=timezone.utc),
        notes=None,
    )
    await db.commit()

    sms_count, disc_count = await enqueue_pickup_notifications(event, db)
    await db.commit()
    assert disc_count == 3
    assert sms_count == 2  # one per owner

    jobs = (await db.execute(select(SMSJob))).scalars().all()
    # Exclude any heads-up jobs (there shouldn't be any here since owners were
    # created via the repo, not the admin create flow).
    phones = sorted(j.phone_number for j in jobs)
    assert phones == ["+15559000001", "+15559000002"]
    # Every pickup notification points owners to discreturn.nl to view their discs.
    assert all("discreturn.nl" in j.message for j in jobs)


async def test_notification_message_collapses_colors_to_comma_string(db):
    from datetime import date, datetime, timezone
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from app.repositories.pickup_event import PickupEventRepository
    from app.services.notification import enqueue_pickup_notifications
    from app.models.pickup_event import SMSJob
    from sqlalchemy import select

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Roger", last_name="", phone_number="+15559001234"
    )
    await DiscRepository(db).create(
        manufacturer="Innova", name="Wave", colors=["white", "red", "blue"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    event = await PickupEventRepository(db).create_event(
        start_at=datetime(2026, 5, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 5, 1, 22, 0, tzinfo=timezone.utc),
        notes=None,
    )
    await db.commit()

    await enqueue_pickup_notifications(event, db)
    await db.commit()

    job = (await db.execute(select(SMSJob))).scalars().one()
    # Ordered colors collapse to a comma-separated string in the SMS body.
    assert "Innova Wave (white, red, blue)" in job.message


async def test_final_notice_wording(db):
    from datetime import date, datetime, timezone
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from app.repositories.pickup_event import PickupEventRepository
    from app.services.notification import enqueue_pickup_notifications, FINAL_NOTICE_THRESHOLD
    from app.models.pickup_event import SMSJob, DiscPickupNotification
    from sqlalchemy import select

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Test", last_name="Owner", phone_number="+15559001111"
    )
    disc = await DiscRepository(db).create(
        manufacturer="Innova", name="Destroyer", colors=["red"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    event = await PickupEventRepository(db).create_event(
        start_at=datetime(2026, 5, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 5, 1, 22, 0, tzinfo=timezone.utc),
        notes=None,
    )
    prior_event = await PickupEventRepository(db).create_event(
        start_at=datetime(2026, 4, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 4, 1, 22, 0, tzinfo=timezone.utc),
        notes=None,
    )
    await db.commit()

    # Stub FINAL_NOTICE_THRESHOLD - 1 prior notifications (on a past event) so next call triggers final.
    for i in range(FINAL_NOTICE_THRESHOLD - 1):
        await PickupEventRepository(db).create_disc_notification(
            disc_id=disc.id, pickup_event_id=prior_event.id, is_final_notice=False
        )
    await db.commit()

    # Trigger the final notice (6th notification).
    await enqueue_pickup_notifications(event, db)
    await db.commit()

    job = (await db.execute(select(SMSJob))).scalars().one()
    # Assert Roger's new formal wording is present.
    assert "FINAL NOTICE:" in job.message
    assert "considered unclaimed" in job.message
    assert "within ten days" in job.message
    assert "donate your disc(s) to the course" in job.message
    assert "We sell donated and unclaimed discs and put the proceeds to the course" in job.message


async def _final_notice_setup(db, phone):
    from datetime import date, datetime, timezone
    from app.repositories.owner import OwnerRepository
    from app.repositories.disc import DiscRepository
    from app.repositories.pickup_event import PickupEventRepository
    from app.services.notification import FINAL_NOTICE_THRESHOLD

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Fn", last_name="Owner", phone_number=phone
    )
    disc = await DiscRepository(db).create(
        manufacturer="Innova", name="Roc", colors=["red"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    ev_repo = PickupEventRepository(db)
    prior = await ev_repo.create_event(
        start_at=datetime(2026, 4, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 4, 1, 22, 0, tzinfo=timezone.utc), notes=None,
    )
    for _ in range(FINAL_NOTICE_THRESHOLD - 1):
        await ev_repo.create_disc_notification(
            disc_id=disc.id, pickup_event_id=prior.id, is_final_notice=False
        )
    await db.commit()
    return disc, ev_repo


async def _new_event(ev_repo, db, month):
    from datetime import datetime, timezone
    ev = await ev_repo.create_event(
        start_at=datetime(2026, month, 1, 20, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, month, 1, 22, 0, tzinfo=timezone.utc), notes=None,
    )
    await db.commit()
    return ev


async def test_final_notice_marks_disc(db):
    from app.services.notification import enqueue_pickup_notifications
    disc, ev_repo = await _final_notice_setup(db, "+15559002222")
    ev = await _new_event(ev_repo, db, 5)
    await enqueue_pickup_notifications(ev, db)
    await db.commit()
    await db.refresh(disc)
    assert disc.final_notice_sent is True


async def test_flagged_disc_gets_no_further_notice_until_cleared(db):
    from sqlalchemy import select
    from app.models.pickup_event import SMSJob
    from app.repositories.disc import DiscRepository
    from app.services.notification import enqueue_pickup_notifications
    disc, ev_repo = await _final_notice_setup(db, "+15559003333")

    ev1 = await _new_event(ev_repo, db, 5)
    await enqueue_pickup_notifications(ev1, db)
    await db.commit()
    assert len((await db.execute(select(SMSJob))).scalars().all()) == 1

    # Flagged: next event sends nothing for this disc.
    ev2 = await _new_event(ev_repo, db, 6)
    sms, discs = await enqueue_pickup_notifications(ev2, db)
    await db.commit()
    assert (sms, discs) == (0, 0)

    # Admin clears flag: one more final notice goes out and re-flags.
    await DiscRepository(db).update(disc, final_notice_sent=False)
    await db.commit()
    ev3 = await _new_event(ev_repo, db, 7)
    sms, discs = await enqueue_pickup_notifications(ev3, db)
    await db.commit()
    assert (sms, discs) == (1, 1)
    jobs = (await db.execute(select(SMSJob))).scalars().all()
    assert "FINAL NOTICE:" in jobs[-1].message
    await db.refresh(disc)
    assert disc.final_notice_sent is True


async def test_heads_up_wording_announces_upcoming_pickup_message(db):
    from datetime import date
    from sqlalchemy import select
    from app.models.pickup_event import SMSJob
    from app.repositories.disc import DiscRepository
    from app.repositories.owner import OwnerRepository
    from app.services.heads_up import maybe_enqueue_heads_up

    owner = await OwnerRepository(db).resolve_or_create(
        first_name="Pat", last_name="Lee", phone_number="+15559005555"
    )
    disc = await DiscRepository(db).create(
        manufacturer="Innova", name="Roc", colors=["red"],
        input_date=date(2026, 4, 1), owner_id=owner.id,
    )
    await maybe_enqueue_heads_up(owner=owner, disc=disc, db=db)
    job = (await db.execute(select(SMSJob))).scalars().one()
    assert job.message == (
        "Hi Pat Lee, this is North Landing Disc Return. We found one of your discs: "
        "Innova Roc (red). View it at https://discreturn.nl. "
        "An additional message will be sent in the next 24 hours advising the date "
        "and time for the next Disc Return at North Landing. "
        "Questions or comments? Email nldiscman@gmail.com. Reply STOP to opt out."
    )
