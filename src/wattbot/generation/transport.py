"""One HTTP attempt in a killable process with the caller's bounded deadline."""
import json
import multiprocessing
import os
import urllib.error
import urllib.request
from functools import partial
from wattbot.generation.llm_io import NoRedirect, TransportError, request_json, openrouter_headers

ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
MODEL = 'deepseek/deepseek-v4.1-flash-1017'
MAX_SOCKET_TIMEOUT_SECONDS = 120


def _http_once(body, key, timeout, endpoint=ENDPOINT):
    return request_json(endpoint, body, key, timeout, headers=openrouter_headers())


def _worker(connection, body, timeout, endpoint=ENDPOINT):
    key = os.environ['OPENROUTER_API_KEY']
    try:
        connection.send({'response':_http_once(body, key, timeout, endpoint)})
    except Exception as error:
        connection.send({'error':str(error).replace(key, '[REDACTED]'),
                         'http_status':getattr(error, 'http_status', None),
                         'raw_response':getattr(error, 'raw_response', '')})
    finally:
        connection.close()


def bounded_call(body, deadline, worker=_worker, *, endpoint=ENDPOINT):
    ctx = multiprocessing.get_context('spawn')
    parent, child = ctx.Pipe(duplex=False)
    target = partial(worker, endpoint=endpoint) if worker is _worker else worker
    process = ctx.Process(target=target,
        args=(child, body, min(deadline, MAX_SOCKET_TIMEOUT_SECONDS)), daemon=True)
    try:
        process.start()
        child.close()
        if not parent.poll(deadline):
            raise TimeoutError(f'OpenRouter wall-clock deadline exceeded ({deadline}s)')
        result = parent.recv()
        if 'error' in result:
            raise TransportError(result['error'], raw_response=result.get('raw_response', ''),
                                 http_status=result.get('http_status'))
        return result['response']
    finally:
        if process.pid:
            if process.is_alive():
                process.terminate()
            process.join(timeout=2)
            if process.is_alive():
                process.kill()
                process.join(timeout=2)
        parent.close()
        child.close()



