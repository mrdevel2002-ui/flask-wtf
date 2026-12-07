from io import BytesIO

from flask import json
from flask import request
from wtforms import BooleanField
from wtforms import FileField
from wtforms import HiddenField
from wtforms import IntegerField
from wtforms import StringField
from wtforms.validators import DataRequired
from wtforms.validators import Length
from wtforms.widgets import HiddenInput

from flask_wtf import FlaskForm


class BasicForm(FlaskForm):
    class Meta:
        csrf = False

    name = StringField(validators=[DataRequired()])
    avatar = FileField()


def test_populate_from_form(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.name.data == "form"

    client.post("/", data={"name": "form"})


def test_populate_from_files(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.avatar.data is not None
        assert form.avatar.data.filename == "flask.png"

    client.post("/", data={"name": "files", "avatar": (BytesIO(), "flask.png")})


def test_populate_from_json(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.name.data == "json"

    client.post("/", data=json.dumps({"name": "json"}), content_type="application/json")


def test_populate_from_json_scalars_as_text(app, client):
    class F(FlaskForm):
        class Meta:
            csrf = False

        name = StringField(validators=[DataRequired(), Length(max=8)])
        count = IntegerField()
        flag = BooleanField()
        tags = StringField()

    @app.route("/", methods=["POST"])
    def index():
        form = F()
        assert form.validate()
        assert form.name.data == "1"
        assert form.count.data == 2
        assert form.flag.data is False
        assert form.tags.raw_data == ["a", "b"]

    client.post(
        "/",
        data=json.dumps({"name": 1, "count": 2, "flag": False, "tags": ["a", "b"]}),
        content_type="application/json",
    )


def test_populate_from_json_rejects_nested_values(app, client):
    class F(FlaskForm):
        class Meta:
            csrf = False

        name = StringField(validators=[DataRequired(), Length(max=8)])

    @app.route("/", methods=["POST"])
    def index():
        form = F()
        assert not form.validate()

    for body in ({"name": {"$ne": None}}, {"name": [["x" * 100]]}, ["name", "x"]):
        rv = client.post("/", data=json.dumps(body), content_type="application/json")
        assert rv.status_code == 400


def test_populate_manually(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm(request.args)
        assert form.name.data == "args"

    client.post("/", query_string={"name": "args"})


def test_populate_none(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm(None)
        assert form.name.data is None

    client.post("/", data={"name": "ignore"})


def test_validate_on_submit(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.is_submitted()
        assert not form.validate_on_submit()
        assert "name" in form.errors

    client.post("/")


def test_no_validate_on_get(app, client):
    @app.route("/", methods=["GET", "POST"])
    def index():
        form = BasicForm()
        assert not form.validate_on_submit()
        assert "name" not in form.errors

    client.get("/")


def test_hidden_tag(req_ctx):
    class F(BasicForm):
        class Meta:
            csrf = True

        key = HiddenField()
        count = IntegerField(widget=HiddenInput())

    f = F()
    out = f.hidden_tag()
    assert all(x in out for x in ("csrf_token", "count", "key"))
    assert "avatar" not in out
    assert "csrf_token" not in f.hidden_tag("count", "key")


def test_set_default_message_language(app, client):
    @app.route("/default", methods=["POST"])
    def default():
        form = BasicForm()
        assert not form.validate_on_submit()
        assert "This field is required." in form.name.errors

    @app.route("/es", methods=["POST"])
    def es():
        app.config["WTF_I18N_ENABLED"] = False

        class MyBaseForm(FlaskForm):
            class Meta:
                csrf = False
                locales = ["es"]

        class NameForm(MyBaseForm):
            name = StringField(validators=[DataRequired()])

        form = NameForm()
        assert form.meta.locales == ["es"]
        assert not form.validate_on_submit()
        assert "Este campo es obligatorio." in form.name.errors

    client.post("/default", data={"name": "  "})
    client.post("/es", data={"name": "  "})
