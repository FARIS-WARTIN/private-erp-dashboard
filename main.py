"""
Private ERP — FastAPI Application
Faris & Onyx workspace management
"""

import os, sys
import traceback
from datetime import datetime, date
from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from database import Project, Task, Comment, Report, init_db, SessionLocal

app = FastAPI(title="Private ERP - Faris & Onyx")

from jinja2 import Environment, FileSystemLoader

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
_jinja_env = Environment(
    loader=FileSystemLoader(os.path.join(BASE_DIR, "templates")),
    auto_reload=True,
    cache_size=0
)
templates = Jinja2Templates(env=_jinja_env)


@app.on_event("startup")
def startup_event():
    init_db()


# ── Helper ──
def parse_date(val):
    if val and val.strip():
        try:
            return datetime.strptime(val.strip(), "%Y-%m-%d").date()
        except:
            return None
    return None


# ════════════════════════════════════════
# DASHBOARD
# ════════════════════════════════════════

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    session = SessionLocal()
    try:
        projects = session.query(Project).order_by(Project.updated_at.desc()).all()
        tasks = session.query(Task).order_by(Task.updated_at.desc()).limit(10).all()

        for p in projects:
            p.task_count = session.query(Task).filter(Task.project_id == p.id).count()

        stats = {
            "total_projects": session.query(Project).count(),
            "active_projects": session.query(Project).filter(Project.status.in_(["Open", "Working"])).count(),
            "total_tasks": session.query(Task).count(),
            "pending_review": session.query(Task).filter(Task.status == "Pending Review").count(),
            "completed": session.query(Task).filter(Task.status == "Completed").count(),
            "faris_tasks": session.query(Task).filter(Task.assignee == "Faris", Task.status != "Completed").count(),
            "Onyx_tasks": session.query(Task).filter(Task.assignee == "Onyx", Task.status != "Completed").count(),
        }
        return templates.TemplateResponse(request, "dashboard.html", {"projects": projects, "tasks": tasks, "stats": stats
        })
    except Exception as ex:
        with open(r"D:\Openclaw\.openclaw\.openclaw\workspace\tmp_crash_log.txt", "w", encoding="utf-8") as lf:
            lf.write(traceback.format_exc())
        raise
    finally:
        session.close()


# ════════════════════════════════════════
# PROJECTS CRUD
# ════════════════════════════════════════

@app.get("/projects", response_class=HTMLResponse)
async def list_projects(request: Request):
    session = SessionLocal()
    try:
        projects = session.query(Project).order_by(Project.updated_at.desc()).all()
        tags = sorted(set(p.tag for p in projects if p.tag))
        for p in projects:
            p.task_count = session.query(Task).filter(Task.project_id == p.id).count()
        return templates.TemplateResponse(request, "projects.html", {"projects": projects, "tags": tags
        })
    finally:
        session.close()


@app.get("/projects/new", response_class=HTMLResponse)
async def new_project_form(request: Request):
    return templates.TemplateResponse(request, "project_form.html", {"project": None})


@app.post("/projects/new")
async def create_project(
    request: Request,
    name: str = Form(...),
    code: str = Form(...),
    tag: str = Form(""),
    description: str = Form(""),
    status: str = Form("Open"),
    priority: str = Form("Medium"),
    start_date: str = Form(""),
    end_date: str = Form(""),
    percent: float = Form(0.0),
):
    session = SessionLocal()
    try:
        existing = session.query(Project).filter(Project.code == code).first()
        if existing:
            return templates.TemplateResponse(request, "project_form.html", {"project": None,
                "error": "Ma du an da ton tai"
            })
        proj = Project(
            name=name, code=code, tag=tag, description=description,
            status=status, priority=priority, percent=percent,
            start_date=parse_date(start_date), end_date=parse_date(end_date)
        )
        session.add(proj)
        session.commit()
        session.refresh(proj)
        return RedirectResponse(f"/projects/{proj.id}", status_code=303)
    finally:
        session.close()


@app.get("/projects/{proj_id}", response_class=HTMLResponse)
async def project_detail(request: Request, proj_id: int):
    session = SessionLocal()
    try:
        project = session.query(Project).filter(Project.id == proj_id).first()
        if not project:
            raise HTTPException(404, "Not found")
        tasks = session.query(Task).filter(Task.project_id == proj_id).order_by(Task.updated_at.desc()).all()
        reports = session.query(Report).filter(Report.project_id == proj_id).order_by(Report.created_at.desc()).all()
        return templates.TemplateResponse(request, "project_detail.html", {"project": project, "tasks": tasks, "reports": reports
        })
    finally:
        session.close()


@app.get("/projects/{proj_id}/edit", response_class=HTMLResponse)
async def edit_project_form(request: Request, proj_id: int):
    session = SessionLocal()
    try:
        project = session.query(Project).filter(Project.id == proj_id).first()
        if not project:
            raise HTTPException(404)
        return templates.TemplateResponse(request, "project_form.html", {"project": project})
    finally:
        session.close()


@app.post("/projects/{proj_id}/edit")
async def update_project(
    proj_id: int,
    name: str = Form(...),
    code: str = Form(...),
    tag: str = Form(""),
    description: str = Form(""),
    status: str = Form("Open"),
    priority: str = Form("Medium"),
    start_date: str = Form(""),
    end_date: str = Form(""),
    percent: float = Form(0.0),
):
    session = SessionLocal()
    try:
        proj = session.query(Project).filter(Project.id == proj_id).first()
        if not proj:
            raise HTTPException(404)
        dup = session.query(Project).filter(Project.code == code, Project.id != proj_id).first()
        if dup:
            raise HTTPException(400)
        proj.name = name
        proj.code = code
        proj.tag = tag
        proj.description = description
        proj.status = status
        proj.priority = priority
        proj.start_date = parse_date(start_date)
        proj.end_date = parse_date(end_date)
        proj.percent = percent
        proj.updated_at = datetime.utcnow()
        session.commit()
        return RedirectResponse(f"/projects/{proj_id}", status_code=303)
    finally:
        session.close()


@app.post("/projects/{proj_id}/delete")
async def delete_project(proj_id: int):
    session = SessionLocal()
    try:
        proj = session.query(Project).filter(Project.id == proj_id).first()
        if proj:
            session.query(Task).filter(Task.project_id == proj_id).delete()
            session.query(Report).filter(Report.project_id == proj_id).delete()
            session.delete(proj)
            session.commit()
        return RedirectResponse("/projects", status_code=303)
    finally:
        session.close()


# ════════════════════════════════════════
# TASKS CRUD
# ════════════════════════════════════════

@app.get("/tasks", response_class=HTMLResponse)
async def list_tasks(request: Request):
    session = SessionLocal()
    try:
        tasks = session.query(Task).order_by(Task.updated_at.desc()).all()
        projects = session.query(Project).order_by(Project.name).all()
        return templates.TemplateResponse(request, "tasks.html", {"tasks": tasks, "projects": projects
        })
    finally:
        session.close()


@app.get("/tasks/new", response_class=HTMLResponse)
async def new_task_form(request: Request, project: int = 0, parent: int = 0):
    session = SessionLocal()
    try:
        projects = session.query(Project).order_by(Project.name).all()
        parent_task = None
        same_project_tasks = []
        if parent:
            parent_task = session.query(Task).filter(Task.id == parent).first()
            if parent_task and parent_task.project_id:
                same_project_tasks = session.query(Task).filter(Task.project_id == parent_task.project_id).order_by(Task.subject).all()
        elif project:
            same_project_tasks = session.query(Task).filter(Task.project_id == project).order_by(Task.subject).all()
        return templates.TemplateResponse(request, "task_form.html", {
            "task": None, "projects": projects, "selected_project": project,
            "parent_task": parent_task, "tasks": same_project_tasks
        })
    finally:
        session.close()


@app.post("/tasks/new")
async def create_task(
    request: Request,
    subject: str = Form(...),
    description: str = Form(""),
    project_id: int = Form(0),
    assignee: str = Form("Onyx"),
    status: str = Form("Open"),
    priority: str = Form("Medium"),
    exp_start_date: str = Form(""),
    exp_end_date: str = Form(""),
    progress: float = Form(0.0),
    parent_id: int = Form(0),
    file_refs: str = Form(""),
):
    session = SessionLocal()
    try:
        if project_id == 0:
            project_id = None
        parent_id_val = parent_id if parent_id else None
        task = Task(
            subject=subject, description=description,
            project_id=project_id, assignee=assignee,
            status=status, priority=priority, progress=progress,
            parent_id=parent_id_val, file_refs=file_refs,
            exp_start_date=parse_date(exp_start_date),
            exp_end_date=parse_date(exp_end_date),
            completed_on=datetime.utcnow() if status == "Completed" else None
        )
        session.add(task)
        session.commit()
        session.refresh(task)
        return RedirectResponse("/tasks", status_code=303)
    finally:
        session.close()


@app.get("/tasks/{task_id}", response_class=HTMLResponse)
async def task_detail(request: Request, task_id: int):
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(404)
        comments = session.query(Comment).filter(Comment.task_id == task_id).order_by(Comment.created_at).all()
        children = session.query(Task).filter(Task.parent_id == task_id).order_by(Task.updated_at.desc()).all()
        file_refs_list = [line.strip() for line in (task.file_refs or "").split("\n") if line.strip()]
        return templates.TemplateResponse(request, "task_detail.html", {
            "task": task, "comments": comments, "children": children, "file_refs_list": file_refs_list
        })
    finally:
        session.close()


@app.get("/tasks/{task_id}/edit", response_class=HTMLResponse)
async def edit_task_form(request: Request, task_id: int):
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(404)
        projects = session.query(Project).order_by(Project.name).all()
        same_project_tasks = []
        if task.project_id:
            same_project_tasks = session.query(Task).filter(
                Task.project_id == task.project_id, Task.id != task_id
            ).order_by(Task.subject).all()
        return templates.TemplateResponse(request, "task_form.html", {
            "task": task, "projects": projects, "selected_project": task.project_id,
            "parent_task": None, "tasks": same_project_tasks
        })
    finally:
        session.close()


@app.post("/tasks/{task_id}/edit")
async def update_task(
    task_id: int,
    subject: str = Form(...),
    description: str = Form(""),
    project_id: int = Form(0),
    assignee: str = Form("Onyx"),
    status: str = Form("Open"),
    priority: str = Form("Medium"),
    exp_start_date: str = Form(""),
    exp_end_date: str = Form(""),
    progress: float = Form(0.0),
    parent_id: int = Form(0),
    file_refs: str = Form(""),
):
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(404)
        task.subject = subject
        task.description = description
        task.project_id = project_id if project_id else None
        task.assignee = assignee
        task.status = status
        task.priority = priority
        task.progress = progress
        task.parent_id = parent_id if parent_id else None
        task.file_refs = file_refs
        task.exp_start_date = parse_date(exp_start_date)
        task.exp_end_date = parse_date(exp_end_date)
        if status == "Completed" and not task.completed_on:
            task.completed_on = datetime.utcnow()
        elif status != "Completed":
            task.completed_on = None
        task.updated_at = datetime.utcnow()
        session.commit()
        return RedirectResponse(f"/tasks/{task_id}", status_code=303)
    finally:
        session.close()


@app.post("/tasks/{task_id}/delete")
async def delete_task(task_id: int):
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if task:
            session.query(Comment).filter(Comment.task_id == task_id).delete()
            session.query(Task).filter(Task.parent_id == task_id).update({"parent_id": None})
            session.delete(task)
            session.commit()
        return RedirectResponse("/tasks", status_code=303)
    finally:
        session.close()


# ── Task Comment CRUD ──

@app.post("/tasks/{task_id}/comment")
async def add_comment(
    task_id: int,
    author: str = Form("Faris"),
    content: str = Form(...),
):
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(404)
        comment = Comment(task_id=task_id, author=author, content=content)
        session.add(comment)
        session.commit()
        return RedirectResponse(f"/tasks/{task_id}", status_code=303)
    finally:
        session.close()


@app.post("/comments/{comment_id}/delete")
async def delete_comment(comment_id: int):
    session = SessionLocal()
    try:
        comment = session.query(Comment).filter(Comment.id == comment_id).first()
        if comment:
            task_id = comment.task_id
            session.delete(comment)
            session.commit()
            return RedirectResponse(f"/tasks/{task_id}", status_code=303)
        return RedirectResponse("/tasks", status_code=303)
    finally:
        session.close()


# ════════════════════════════════════════
# REPORTS CRUD
# ════════════════════════════════════════

@app.get("/reports", response_class=HTMLResponse)
async def list_reports(request: Request):
    session = SessionLocal()
    try:
        reports = session.query(Report).order_by(Report.created_at.desc()).all()
        projects = session.query(Project).order_by(Project.name).all()
        return templates.TemplateResponse(request, "reports.html", {"reports": reports, "projects": projects
        })
    finally:
        session.close()


@app.get("/reports/new", response_class=HTMLResponse)
async def new_report_form(request: Request, project: int = 0):
    session = SessionLocal()
    try:
        projects = session.query(Project).order_by(Project.name).all()
        return templates.TemplateResponse(request, "report_form.html", {"report": None, "projects": projects, "selected_project": project
        })
    finally:
        session.close()


@app.post("/reports/new")
async def create_report(
    request: Request,
    title: str = Form(...),
    content: str = Form(""),
    report_type: str = Form("daily"),
    project_id: int = Form(0),
):
    session = SessionLocal()
    try:
        report = Report(
            title=title, content=content,
            report_type=report_type,
            project_id=project_id if project_id else None,
            author="Onyx"
        )
        session.add(report)
        session.commit()
        session.refresh(report)
        return RedirectResponse(f"/reports/{report.id}", status_code=303)
    finally:
        session.close()


@app.get("/reports/{report_id}", response_class=HTMLResponse)
async def report_detail(request: Request, report_id: int):
    session = SessionLocal()
    try:
        report = session.query(Report).filter(Report.id == report_id).first()
        if not report:
            raise HTTPException(404)
        return templates.TemplateResponse(request, "report_detail.html", {"report": report
        })
    finally:
        session.close()


@app.get("/reports/{report_id}/edit", response_class=HTMLResponse)
async def edit_report_form(request: Request, report_id: int):
    session = SessionLocal()
    try:
        report = session.query(Report).filter(Report.id == report_id).first()
        if not report:
            raise HTTPException(404)
        projects = session.query(Project).order_by(Project.name).all()
        return templates.TemplateResponse(request, "report_form.html", {"report": report, "projects": projects, "selected_project": report.project_id
        })
    finally:
        session.close()


@app.post("/reports/{report_id}/edit")
async def update_report(
    report_id: int,
    title: str = Form(...),
    content: str = Form(""),
    report_type: str = Form("daily"),
    project_id: int = Form(0),
):
    session = SessionLocal()
    try:
        report = session.query(Report).filter(Report.id == report_id).first()
        if not report:
            raise HTTPException(404)
        report.title = title
        report.content = content
        report.report_type = report_type
        report.project_id = project_id if project_id else None
        report.updated_at = datetime.utcnow()
        session.commit()
        return RedirectResponse(f"/reports/{report_id}", status_code=303)
    finally:
        session.close()


@app.post("/reports/{report_id}/delete")
async def delete_report(report_id: int):
    session = SessionLocal()
    try:
        report = session.query(Report).filter(Report.id == report_id).first()
        if report:
            session.delete(report)
            session.commit()
        return RedirectResponse("/reports", status_code=303)
    finally:
        session.close()


# ════════════════════════════════════════
# API
# ════════════════════════════════════════

@app.get("/api/projects")
async def api_projects():
    session = SessionLocal()
    try:
        projects = session.query(Project).order_by(Project.updated_at.desc()).all()
        return [{"id": p.id, "code": p.code, "name": p.name, "status": p.status, "percent": p.percent} for p in projects]
    finally:
        session.close()


@app.get("/api/tasks")
async def api_tasks():
    session = SessionLocal()
    try:
        tasks = session.query(Task).order_by(Task.updated_at.desc()).limit(20).all()
        return [{"id": t.id, "subject": t.subject, "status": t.status, "assignee": t.assignee, "progress": t.progress} for t in tasks]
    finally:
        session.close()


@app.get("/api/tasks/{task_id}/comments")
async def api_task_comments(task_id: int):
    session = SessionLocal()
    try:
        comments = session.query(Comment).filter(Comment.task_id == task_id).order_by(Comment.created_at).all()
        return [{"id": c.id, "author": c.author, "content": c.content, "created_at": c.created_at.isoformat() if c.created_at else None} for c in comments]
    finally:
        session.close()


@app.get("/api/tasks/{task_id}/children")
async def api_task_children(task_id: int):
    session = SessionLocal()
    try:
        children = session.query(Task).filter(Task.parent_id == task_id).order_by(Task.updated_at.desc()).all()
        return [{"id": t.id, "subject": t.subject, "status": t.status, "assignee": t.assignee, "progress": t.progress} for t in children]
    finally:
        session.close()


# ════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    print("Starting Private ERP on http://127.0.0.1:8001")
    uvicorn.run(app, host="127.0.0.1", port=8001)
