from player import client

def get_installed_models():
    response = client.list()

    models = [model.model for model in response.models]

    return models