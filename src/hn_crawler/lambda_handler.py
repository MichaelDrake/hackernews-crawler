"""AWS Lambda entry point: runs the FastAPI app behind API Gateway."""

from mangum import Mangum

from hn_crawler.api import app

handler = Mangum(app, lifespan="off")
