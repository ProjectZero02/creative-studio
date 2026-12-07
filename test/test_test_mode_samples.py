# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""With Test Mode on, a Home job shows a sample result, never a red failure (audit A6)."""

import pytest

from common import app_settings, mock_generation, test_mode
from services import live_jobs
from services.live_jobs import DONE, LiveJobs

ADMIN = "admin@example.test"


@pytest.fixture
def testing(tmp_path, monkeypatch):
    monkeypatch.setattr(app_settings, "LOCAL_PATH", str(tmp_path / "s.json"))
    monkeypatch.setattr(app_settings, "_local", lambda: True)
    monkeypatch.setattr(test_mode, "forced", lambda: False)
    monkeypatch.delenv("GENMEDIA_MOCK_GENERATION", raising=False)
    monkeypatch.setattr(mock_generation, "fake_wait", lambda *_a, **_k: None)
    app_settings.clear_cache()
    test_mode.clear_cache()
    test_mode.set_for(ADMIN, True)
    yield
    app_settings.clear_cache()
    test_mode.clear_cache()


def _real_runners_that_hit_the_backstop():
    def blocked(_job):
        test_mode.guard("a test call")
        raise AssertionError("the backstop should have stopped this")

    return {k: blocked for k in ("image", "video", "music", "voice", "story")}


def test_the_runner_is_picked_knowing_whose_job_it_is(testing, monkeypatch):
    monkeypatch.setattr(live_jobs, "_real_image", lambda _job: pytest.fail("paid runner used"))
    jobs = LiveJobs()
    job = jobs.submit(ADMIN, "image", "a red bicycle", run_async=False)
    assert job.status == DONE
    assert job.sample is True
    assert job.display_url


@pytest.mark.parametrize("kind", ["image", "video", "music", "voice", "story"])
def test_a_blocked_call_becomes_a_sample_not_a_failure(testing, kind):
    jobs = LiveJobs(runners=_real_runners_that_hit_the_backstop())
    job = jobs.submit(ADMIN, kind, "anything", run_async=False)
    assert job.status == DONE, job.error
    assert job.sample is True and job.error == ""
    assert job.display_url
    assert job.public()["sample"] is True


def test_people_without_test_mode_get_real_results(testing):
    jobs = LiveJobs(runners={"image": lambda job: live_jobs.RunResult("gs://b/x.png", "https://x", "image/png")})
    job = jobs.submit("someone@example.test", "image", "a cat", run_async=False)
    assert job.status == DONE and job.sample is False
