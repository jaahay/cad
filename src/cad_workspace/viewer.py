from time import monotonic, sleep


def deliver_scene(show, status, objects, **kwargs):
    """Confirm a model update: OCP show() can return normally on disconnect."""
    previous = status()
    previous_seq = previous.get("model_seq") if isinstance(previous, dict) else None
    show(*objects, **kwargs)
    deadline = monotonic() + 10
    while True:
        response = status()
        seq = response.get("model_seq") if isinstance(response, dict) else None
        if type(seq) is int and seq != previous_seq:
            return
        if monotonic() >= deadline:
            raise RuntimeError("Viewer did not confirm the new model")
        sleep(0.1)
