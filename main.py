from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from database import init_db, get_db_connection
from passlib.context import CryptContext
from starlette.middleware.sessions import SessionMiddleware

templates = Jinja2Templates(directory="templates")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
app.add_middleware(SessionMiddleware, secret_key="supersecretkey")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("base.html", {"request": request})


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    message = request.session.pop("message", None)
    return templates.TemplateResponse("register.html", {"request": request, "message": message})


def login_requred(request: Request):
    user = request.session.get("username")
    if not user:
        return RedirectResponse("/login", status_code=303)
    
    return user


@app.post("/register")
def register_user(request: Request, username: str = Form(...), password: str = Form(...)):

    hashed = hash_password(password)
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, hashed)
        )
        conn.commit()
    except:
        conn.close()
        # return {"error": "username already exists"}
        request.session["message"] = "Username already exists!"
        return RedirectResponse("/register", status_code=303)
    conn.close()

    return RedirectResponse("/login", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    message = request.session.pop("message", None)
    return templates.TemplateResponse("login.html", {"request": request, "message": message})


@app.post("/login")
def login_user(request: Request, username: str = Form(...), password: str = Form(...)):

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()

    # print("USER:", user)
    # print("username:", user["username"])
    # print("password:", user["password"])
    # print("provided password:", password)

    print("TYPE hashed:", type(user["password"]))
    print("VALUE hashed:", user["password"])

    if not user or not verify_password(password, user["password"]):
        request.session["message"] = "Invalid username or password"
        return RedirectResponse("/login", status_code=303)

    # fetch tasks for that user here and pass to session object
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE user_id = ?", (user["id"],))
    tasks = cursor.fetchall()
    conn.close()

    request.session["username"] = username
    request.session["tasks"] = [dict(task) for task in tasks]
    request.session["user_id"] = user["id"]
    # print("USER ID:", user["id"])
    # print("TASKS:", tasks)
    return RedirectResponse("/tasks", status_code=303)



@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request):
    username = login_requred(request)

    if isinstance(username, RedirectResponse):
        return username
    
    user_id = request.session.get("user_id")
    # fetch tasks for that user here and pass to session object
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE user_id = ?", (user_id,))
    tasks = cursor.fetchall()
    conn.close()

    print(f"USER ID: {user_id}, TASKS: {tasks}")

    error = request.query_params.get("error")
    
    # tasks = request.session.get("tasks", [])
    # tasks = ["task 1", "task 2", "task 3"]
    # request.session["tasks"] = [dict(task) for task in tasks]
    
    return templates.TemplateResponse(
        "tasks.html", 
        {
            "request": request, 
            "username": username, 
            "tasks": [dict(task) for task in tasks],
            "error": error
        }
    )



# @app.post("/tasks")
# async def create_task(request: Request):
#     form = await request.form()
#     print(form)


@app.post("/tasks")
def create_task(request: Request, title: str = Form(""), content: str = Form("")):
    username = login_requred(request)

    if isinstance(username, RedirectResponse):
        return username
    
    user_id = request.session.get("user_id")
    tasks = request.session.get("tasks", [])
    print(f"USER ID: {user_id}, TITLE {title}, CONTENT: {content}")

    if not title.strip() or not content.strip():
        return RedirectResponse("/tasks?error=empty", status_code=303)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (user_id, title, content) VALUES (?, ?, ?)",
        (user_id, title, content)
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/tasks", status_code=303)


@app.post("/delete/{task_id}")
def delete_task(request: Request, task_id: int):
    user_id = request.session.get("user_id")

    print(f"USER ID: {user_id}, TASK ID: {task_id}")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
    conn.commit()
    conn.close()

    return RedirectResponse("/tasks", status_code=303)


@app.post("/edit/{task_id}")
def edit_task(request: Request, task_id: int, title: str = Form(""), content: str = Form("")):
    user_id = request.session.get("user_id")

    print(f"USER ID: {user_id}, TASK ID: {task_id}, TITLE: {title}, CONTENT: {content}")

    if not title.strip() or not content.strip():
        return RedirectResponse("/tasks?error=empty", status_code=303)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE tasks SET title = ?, content = ? WHERE id = ? AND user_id = ?",
        (title, content, task_id, user_id)
    )
    conn.commit()
    conn.close()

    return RedirectResponse("/tasks", status_code=303)

@app.get("/edit/{task_id}", response_class=HTMLResponse)
def edit_task_page(request: Request, task_id: int):
    username = login_requred(request)

    if isinstance(username, RedirectResponse):
        return username
    
    user_id = request.session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
    task = cursor.fetchone()
    conn.close()
    # print(f"USER ID: {user_id}, TASK ID: {task_id}, TITLE: {title}, CONTENT: {content}")
    print(f"USER ID: {user_id}, TASK ID: {task_id}")

    if not task:
        return RedirectResponse("/tasks?error=notfound", status_code=303)

    return templates.TemplateResponse(
        "edit.html", 
        {
            "request": request, 
            "username": username, 
            "task": dict(task)
        }
    )

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)





def hash_password(password: str):
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str):
    # print("hashed password:", hashed)
    # print("provided password:", password)
    return pwd_context.verify(password, hashed)