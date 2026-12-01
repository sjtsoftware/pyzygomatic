'''
The main module of PyZygomatic
'''

from json import dumps
from typing import Callable

class WApplication:
    '''
    This class supports API only.
    '''

    def __init__(self):
        self.routers = []

    def __del__(self):
        del self.routers

    def __call__(self, environment: dict, callback: Callable) -> bytes:
        _status, _callable = self.find(environment['PATH_INFO'])
        _headers = [('Content-Type', 'application/json; charset=utf-8')]
        callback(_status, _headers)
        yield _callable().encode('utf-8')

    def route(self, path: str):
        def _decorator(_callable: Callable):
            self.routers.append({})
            self.routers[-1]['path'] = path
            self.routers[-1]['call'] = _callable
            return _callable
        return _decorator

    def find(self, path: str):
        for router in self.routers:
            if router['path'] == path:
                _callable = router['call']
                _status = '200 OK'
                break
        else:
            def _error_404() -> str:
                return dumps({'message': 'Resources not found.'})
            return '404 NOT FOUND', _error_404
        return _status, _callable

class SApplication:
    '''
    This class supports API only.
    '''

    def __init__(self):
        self.routers = []

    def __del__(self):
        del self.routers

    def route(self, path: str):
        def _decorator(_callable: Callable):
            self.routers.append({})
            self.routers[-1]['path'] = path
            self.routers[-1]['call'] = _callable
            return _callable
        return _decorator

    def find(self, path: str):
        for router in self.routers:
            if router['path'] == path:
                _callable = router['call']
                _status = 200
                break
        else:
            def _error_404() -> str:
                return dumps({'message': 'Resources not found.'})
            _status = 404
            return _status, _error_404
        return _status, _callable

    async def __call__(self, scope: dict, receive: Callable, send: Callable):
        await send({
            'type': 'http.response.start',
            'status': 200,
            'headers': [
                [b'content-type', b'text/plain'],
            ]
        })
        await send({
            'type': 'http.response.body',
            'body': b'Hello, world!',
        })

ZygoWApp = WApplication
'''
Set another name of Application class.
'''

ZygoSApp = SApplication
'''
Set another name of Application class.
'''

__all__ = []
__all__.append('ZygoWApp')
__all__.append('ZygoSApp')
