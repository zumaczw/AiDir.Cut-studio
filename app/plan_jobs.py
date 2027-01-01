"""Tracked tasks with local completion receipts."""

import hashlib
import studio_ledger as ledger
import json
import re
import subprocess
import threading
import time
import desk_runtime as runtime


class PlanJobs:
    def __init__(self,scope=None):
        self.scope=scope
        self.lock = threading.Lock()
        self.jobs = {}

    def _prune(self):
        for token, job in list(self.jobs.items()):
            if job.get("end", float("inf")) < time.monotonic() - 1800:
                del self.jobs[token]

    @staticmethod
    def _token(b):
        token = b.get("requestId")
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
            raise ValueError("方案任务编号无效")
        return token

    @staticmethod
    def _view(job):
        elapsed = job.get("end", time.monotonic()) - job["start"]
        return dict(job["response"], elapsed=int(elapsed))

    def status(self, b):
        digest=None
        token = self._token(b)
        with self.lock:
            self._prune()
            from studio_flow import root
            job = self.jobs.get(token)
            if self.scope and (not job or job['receipt'][0]!=root):
                job=None
                prior=ledger.lookup(root,self.scope,token,digest)
                if prior:return prior
            return self._view(job) if job else {"phase": "missing"}

    def control(self, b):
        token = self._token(b)
        action = b.get("action")
        with self.lock:
            job = self.jobs.get(token)
            from studio_flow import root

            if (
                not job
                or (self.scope and job["receipt"][0] != root)
                or job["op"] not in runtime.adjustable
            ):
                raise ValueError("未找到可暂停的原任务")
            if b.get("key", "") != job["key"]:
                raise ValueError("请回到原项目操作任务")
            if "end" in job or job.get("sealed"):
                return self._view(job)
            if action == "pause":
                job["gate"].clear()
                if job["response"]["phase"] != "paused":
                    job["response"]["phase"] = "pausing"
            elif action == "resume":
                if job.get("stop"):
                    raise ValueError("已开始结束任务")
                job["gate"].set()
                job["response"]["phase"] = job["phase"]
            elif action == "stop" and b.get("confirmed") is True:
                job["stop"] = True
                job["response"]["phase"] = "stopping"
                job["gate"].set()
            else:
                raise ValueError("请确认要操作的任务")
            return self._view(job)

    def start(self, b, run, *, task=False):
        token = self._token(b)
        text = json.dumps(b,sort_keys=True) if task else b.get("text")
        if not task and b.get("confirmed") is not True:
            raise ValueError("请先确认发送给 Agent")
        if not isinstance(text, str) or not text.strip() or (not task and len(text) > 50000):
            raise ValueError("请填写创作要求，内容总长不超过 5 万字")
        strength = runtime.effort(b.get("effort", "low"))
        digest = hashlib.sha256(
            (text if task or strength == "low" else strength + "\0" + text).encode()
        ).digest()
        with self.lock:
            self._prune()
            from studio_flow import root
            job = self.jobs.get(token)
            if self.scope and (not job or job['receipt'][0]!=root):
                job=None
                prior=ledger.lookup(root,self.scope,token,digest)
                if prior:return prior
            if job:
                if digest != job["digest"]:
                    raise ValueError("任务编号与创意不一致，未重复生成")
                return self._view(job)
            if any("end" not in item for item in self.jobs.values()):
                raise ValueError("工作台已有任务正在处理，请在原标签页查看。未重复提交。")
            job = dict(start=time.monotonic(), digest=digest, task=task, response=dict(phase="starting"))
            job.update(
                effort=strength,
                op=b.get("op", "author"),
                key=b.get("key", ""),
                gate=threading.Event(),
                phase="starting",
            )
            job["gate"].set()
            if self.scope:
                ledger.begin(root,self.scope,token,b,digest)
                job['receipt']=(root,self.scope,token)
            self.jobs[token] = job
            try:
                threading.Thread(target=self._execute, args=(job, run, text), daemon=True).start()
            except RuntimeError:
                del self.jobs[token]
                raise
            return self._view(job)

    def _execute(self, job, run, text):
        def progress(phase):
            while True:
                with self.lock:
                    job["phase"] = phase
                    if job.get("stop"):
                        raise ValueError(
                            "已中止后续步骤，已保存的工作台结果保留。已发出的请求仍可能计费。"
                        )
                    at_checkpoint = phase.startswith(("拆镜 ", "选片 ")) or phase in {
                        "running",
                        "connecting",
                        "splitting",
                        "ranking",
                        "sources",
                        "selected",
                        "beforeAgent",
                        "beforeCommit",
                        "collected",
                    }
                    if job["gate"].is_set() or not at_checkpoint:
                        if phase == "beforeCommit":
                            job["sealed"] = True
                        job["response"] = dict(phase=phase if job["gate"].is_set() else "pausing")
                        return
                    job["response"] = dict(phase="paused", checkpoint=phase)
                if not job["gate"].wait(1800):
                    raise ValueError("暂停超过 30 分钟，已停止后续步骤。已保存的剪辑断点保留。")

        strength = runtime.reasoning.set(job["effort"])
        context = runtime.checkpoint.set(progress)

        try:
            if job["task"]:
                result = run(json.loads(text),progress)
                json.dumps(result)
                if job["op"] in {"director", "analyzeSources"}:
                    progress("collected")
                response = dict(phase="ready", result=result)
            else:
                result = run(dict(op="author", confirmed=True, text=text), progress)
                progress("collected")
                plan = result.get("text")
                if not isinstance(plan, str) or not plan.strip() or len(plan) > 50000:
                    raise ValueError("Agent 返回的方案为空或超过 5 万字，原文已保留。")
                response = dict(phase="ready", text=plan, title=str(result.get("title") or "")[:56])
        except subprocess.TimeoutExpired:
            response = dict(phase="failed", error="Agent 生成超时，请先核对用量。")
        except ValueError as exc:
            response = dict(phase="failed", error=str(exc)[:320] or "方案生成失败")
        except Exception:
            response = dict(phase="failed", error="本机未能接收结果，请检查 Agent 连接。")
        finally:
            runtime.reasoning.reset(strength)
            runtime.checkpoint.reset(context)
        with self.lock:
            job.update(response=response, end=time.monotonic())
            ledger.finish(job)
        timer = threading.Timer(1801, self.expire)
        timer.daemon = True
        timer.start()

    def expire(self):
        with self.lock:
            self._prune()


plans = PlanJobs("author")
tasks = PlanJobs("flow")
