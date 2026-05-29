from miniforge.routing import Router


def test_static_route_match():
    router = Router()

    @router.get("/")
    def home():
        return {"ok": True}

    match = router.match("GET", "/")
    assert match is not None
    assert match.route.endpoint is home


def test_path_params():
    router = Router()

    @router.get("/users/{user_id}")
    def get_user():
        return None

    match = router.match("GET", "/users/123")
    assert match is not None
    assert match.path_params == {"user_id": "123"}
