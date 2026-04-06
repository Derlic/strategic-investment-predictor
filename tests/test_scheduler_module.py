from sip.core.settings import Settings
from sip.pipeline.orchestration.scheduler import create_scheduler


def test_create_scheduler_registers_full_pipeline_job() -> None:
    settings = Settings(SIP_SCHEDULER_CRON="0 2 * * *")
    scheduler = create_scheduler(settings)

    jobs = scheduler.get_jobs()
    assert len(jobs) == 1
    assert jobs[0].id == "full_pipeline"
