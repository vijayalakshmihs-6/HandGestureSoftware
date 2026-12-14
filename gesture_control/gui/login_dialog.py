"""Sign in to the local Owlnyx account service and show local recovery guidance."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from gesture_control.auth_client import AuthError, OwlnyxAuthClient


class LoginDialog(QDialog):
    def __init__(self, auth_client: OwlnyxAuthClient) -> None:
        super().__init__()
        self.auth_client = auth_client
        self.mode = "login"
        self.registering = False
        self.setWindowTitle("Sign in to Hand Gesture Control")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        heading = QLabel("Hand Gesture Control")
        heading.setObjectName("title")
        layout.addWidget(heading)
        subtitle = QLabel("Sign in with your Owlnyx account to continue.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("accountName")
        self.name_edit.setMaxLength(64)
        self.name_edit.setPlaceholderText("Your name")
        form.addRow("Name", self.name_edit)

        self.email_edit = QLineEdit()
        self.email_edit.setObjectName("email")
        self.email_edit.setMaxLength(254)
        self.email_edit.setPlaceholderText("you@example.com")
        self.email_edit.setClearButtonEnabled(True)
        form.addRow("Email", self.email_edit)

        self.password_edit = QLineEdit()
        self.password_edit.setObjectName("password")
        self.password_edit.setMaxLength(128)
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("Password")
        self.password_edit.returnPressed.connect(self._submit)
        form.addRow("Password", self.password_edit)

        self.confirm_edit = QLineEdit()
        self.confirm_edit.setObjectName("confirmPassword")
        self.confirm_edit.setMaxLength(128)
        self.confirm_edit.setEchoMode(QLineEdit.Password)
        self.confirm_edit.setPlaceholderText("Confirm password")
        form.addRow("Confirm password", self.confirm_edit)
        layout.addLayout(form)
        self._fields = {
            "name": self.name_edit,
            "email": self.email_edit,
            "password": self.password_edit,
            "confirm": self.confirm_edit,
        }
        self._labels = {name: form.labelForField(field) for name, field in self._fields.items()}

        self.policy_label = QLabel("Use at least 8 characters, one uppercase letter, and one special symbol.")
        self.policy_label.setObjectName("subtitle")
        self.policy_label.setWordWrap(True)
        layout.addWidget(self.policy_label)

        self.error_label = QLabel("")
        self.error_label.setObjectName("error")
        self.error_label.setWordWrap(True)
        self.error_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.error_label)

        actions = QHBoxLayout()
        self.submit_button = QPushButton("Sign in")
        self.submit_button.setObjectName("primary")
        self.submit_button.clicked.connect(self._submit)
        actions.addWidget(self.submit_button)
        self.mode_button = QPushButton("Create an account")
        self.mode_button.clicked.connect(self._toggle_mode)
        actions.addWidget(self.mode_button)
        layout.addLayout(actions)

        self.forgot_button = QPushButton("Forgot password?")
        self.forgot_button.setFlat(True)
        self.forgot_button.clicked.connect(lambda: self._set_mode("forgot"))
        layout.addWidget(self.forgot_button, alignment=Qt.AlignLeft)

        backend_note = QLabel("The local sign-in service starts automatically with the app.")
        backend_note.setObjectName("subtitle")
        backend_note.setWordWrap(True)
        layout.addWidget(backend_note)
        self._set_mode("login")
        self.email_edit.setFocus()

    def _set_mode(self, mode: str) -> None:
        self.mode = mode
        self.registering = mode == "register"
        visible_fields = {
            "login": {"email", "password"},
            "register": {"name", "email", "password", "confirm"},
            "forgot": {"email"},
        }[mode]
        for name, field in self._fields.items():
            field.setVisible(name in visible_fields)
            label = self._labels[name]
            if label is not None:
                label.setVisible(name in visible_fields)
        self.policy_label.setVisible(mode == "register")
        self.forgot_button.setVisible(mode == "login")
        self.submit_button.setText(
            {"login": "Sign in", "register": "Create account", "forgot": "Show reset instructions"}[mode]
        )
        self.mode_button.setText("Create an account" if mode == "login" else "Back to sign in")
        self.mode_button.setVisible(mode != "forgot")
        self.error_label.clear()

    def _toggle_mode(self) -> None:
        self._set_mode("register" if self.mode == "login" else "login")

    @staticmethod
    def _password_error(password: str) -> str:
        if len(password) < 8:
            return "Use a password of at least 8 characters."
        if not any(char.isupper() for char in password):
            return "Include at least one uppercase letter."
        if not any(not char.isalnum() and not char.isspace() for char in password):
            return "Include at least one special symbol."
        return ""

    def _submit(self) -> None:
        self.error_label.clear()
        email = self.email_edit.text().strip()
        password = self.password_edit.text()
        try:
            if self.mode == "login":
                if not email or not password:
                    self.error_label.setText("Enter your email and password.")
                    return
                self.auth_client.login(email, password)
                self.accept()
            elif self.mode == "register":
                self._register(email, password)
            else:
                self._show_local_reset_instructions()
        except AuthError as exc:
            self.error_label.setText(str(exc))
        finally:
            self.submit_button.setEnabled(True)

    def _register(self, email: str, password: str) -> None:
        name = self.name_edit.text().strip()
        if not email or not password:
            self.error_label.setText("Enter your email and password.")
            return
        if not name:
            self.error_label.setText("Enter your name.")
            return
        password_error = self._password_error(password)
        if password_error:
            self.error_label.setText(password_error)
            return
        if password != self.confirm_edit.text():
            self.error_label.setText("Passwords do not match.")
            return
        self.auth_client.register(name, email, password)
        self.accept()

    def _show_local_reset_instructions(self) -> None:
        email = self.email_edit.text().strip()
        if not email:
            self.error_label.setText("Enter the account email address to show the local reset command.")
            return
        self.error_label.setText(
            "Reset this account locally from PowerShell in the project folder. "
            "The command prompts for your new password without displaying it, then signs out all sessions:\n\n"
            f".venv\\Scripts\\python.exe -m backend.reset_password {email}"
        )
