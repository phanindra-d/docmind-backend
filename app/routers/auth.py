# Authentication router - register, login, logout endpoints

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.models import get_db, User
from app.core.auth import hash_password, verify_password, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


# Request/Response models
class LoginRequest(BaseModel):
    """Login request body."""
    username: str
    password: str


class RegisterRequest(BaseModel):
    """Registration request body."""
    username: str
    password: str


@router.post("/register")
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """
    Register new user account.

    Request:
        {
            "username": "john_doe",
            "password": "secure123"
        }

    Returns:
        {
            "success": true,
            "message": "User created successfully",
            "user": {"id": "...", "username": "john_doe"}
        }

    Raises:
        400 if username already taken
    """
    # Check if username exists
    existing_user = db.query(User).filter(User.username == request.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )

    # Create user with hashed password
    user = User(
        username=request.username,
        password_hash=hash_password(request.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "success": True,
        "message": "User created successfully",
        "user": user.to_dict()
    }


@router.post("/login")
def login(
    request: LoginRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """
    Login with username/password.

    Request:
        {
            "username": "john_doe",
            "password": "secure123"
        }

    Sets session cookie and returns:
        {
            "success": true,
            "message": "Logged in successfully",
            "user": {"id": "...", "username": "john_doe"}
        }

    Raises:
        401 if credentials incorrect
    """
    # Find user by username
    user = db.query(User).filter(User.username == request.username).first()

    # Verify user exists and password matches
    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    # Set session (creates cookie)
    req.session["user_id"] = str(user.id)
    req.session["username"] = user.username

    return {
        "success": True,
        "message": "Logged in successfully",
        "user": user.to_dict()
    }


@router.post("/logout")
def logout(req: Request):
    """
    Logout current user.

    Clears session cookie.

    Returns:
        {
            "success": true,
            "message": "Logged out successfully"
        }
    """
    req.session.clear()

    return {
        "success": True,
        "message": "Logged out successfully"
    }


@router.get("/me")
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """
    Get current user info from session.

    Requires authentication (session cookie).

    Returns:
        {"id": "...", "username": "...", "created_at": "..."}

    Raises:
        401 if not logged in
    """
    return current_user.to_dict()
