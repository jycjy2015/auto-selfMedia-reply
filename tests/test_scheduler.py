import unittest


class TaskSchedulerTests(unittest.TestCase):
    def test_start_and_shutdown_toggle_running_state(self):
        from src.scheduler import TaskScheduler

        scheduler = TaskScheduler()
        self.assertFalse(scheduler.is_running())

        scheduler.start()
        self.assertTrue(scheduler.is_running())

        scheduler.shutdown()
        self.assertFalse(scheduler.is_running())

    def test_interval_job_tracks_state_and_next_run(self):
        from src.scheduler import TaskScheduler

        scheduler = TaskScheduler()
        job_id = scheduler.add_interval_job(lambda: None, minutes=15, name='heartbeat')

        jobs = scheduler.get_jobs()
        self.assertIn(job_id, jobs)
        self.assertEqual('interval', jobs[job_id]['type'])
        self.assertEqual('scheduled', jobs[job_id]['status'])
        self.assertEqual(15, jobs[job_id]['minutes'])
        self.assertTrue(jobs[job_id]['next_run_at'])

    def test_pause_resume_and_remove_job_update_state(self):
        from src.scheduler import TaskScheduler

        scheduler = TaskScheduler()
        job_id = scheduler.add_cron_job(lambda: None, hour=9, minute=30, name='daily-job')

        scheduler.pause_job(job_id)
        self.assertEqual('paused', scheduler.get_jobs()[job_id]['status'])

        scheduler.resume_job(job_id)
        self.assertEqual('scheduled', scheduler.get_jobs()[job_id]['status'])

        scheduler.remove_job(job_id)
        self.assertNotIn(job_id, scheduler.get_jobs())
