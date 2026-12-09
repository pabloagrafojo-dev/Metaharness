"""Rutas de las máquinas de trabajo del proyecto activo."""
from __future__ import annotations

from typing import Any

from ..flows import runner, schedule, store, templates
from ..policy.modes import Mode
from ..workspace.project import current_workspace


def flows(query: dict[str, str]) -> dict[str, Any]:
    return {"flows": store.list_flows(current_workspace()), "runnable": sorted(runner.SUPPORTED)}


def flow(query: dict[str, str]) -> dict[str, Any]:
    return store.read(current_workspace(), query.get("id", ""))


def save(payload: dict[str, Any]) -> dict[str, Any]:
    labels = payload.get("labels") if isinstance(payload.get("labels"), dict) else {}
    saved = store.save(current_workspace(), str(payload.get("name", "")), payload.get("nodes"),
                       payload.get("edges"), str(payload.get("goal", "")), labels)
    return {"id": saved["id"], "version": saved["version"], "path": f"{store.FOLDER}/{saved['id']}.json"}


def from_template(payload: dict[str, Any]) -> dict[str, Any]:
    saved = templates.create(current_workspace(), str(payload.get("template", "")))
    return {"id": saved["id"], "version": saved["version"], "name": saved["name"]}


def schedules(query: dict[str, str]) -> dict[str, Any]:
    wanted, root = query.get("flow", ""), str(current_workspace().root)
    return {"schedules": [item for item in schedule.entries()
                          if not wanted or (item["flow"] == wanted and item["root"] == root)]}


def schedule_remove(payload: dict[str, Any]) -> dict[str, Any]:
    schedule.remove(str(payload.get("id", "")))
    return schedules({})


def run_start(payload: dict[str, Any]) -> dict[str, Any]:
    return runner.start(str(payload.get("id", "")), str(payload.get("request", "")).strip(),
                        Mode(payload.get("mode", Mode.ASK.value)))


def run_decide(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload.get("approved"), bool):
        raise ValueError("Falta la decisión.")
    return runner.decide(str(payload.get("run", "")), payload["approved"], payload.get("forSession") is True,
                         str(payload.get("notes") or ""))


GET_ROUTES = {"api/flows": flows, "api/flows/read": flow,
              "api/flows/templates": lambda query: {"templates": templates.overview()},
              "api/flows/schedules": schedules,
              "api/flows/run": lambda query: runner.read(query.get("id", "")),
              "api/flows/runs": lambda query: {"runs": runner.recent(query.get("flow", ""),
                                                                     project=current_workspace().name)}}
POST_ROUTES = {"/api/flows/save": save, "/api/flows/from-template": from_template,
               "/api/flows/schedules/save": schedule.save,
               "/api/flows/schedules/remove": schedule_remove,
               "/api/flows/run": run_start, "/api/flows/run/decide": run_decide,
               "/api/flows/run/stop": lambda payload: runner.stop(str(payload.get("run", ""))),
               "/api/flows/run/answer": lambda payload: runner.answer(str(payload.get("run", "")),
                                                                      str(payload.get("text", ""))),
               "/api/flows/run/resume": lambda payload: runner.resume(str(payload.get("run", "")))}
