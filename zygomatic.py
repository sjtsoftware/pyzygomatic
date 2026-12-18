'''
The main module of PyZygomatic
'''

from json import dumps
from re import finditer as refi
from re import fullmatch as rfm
from typing import Callable, Iterator

def responseNotFound() -> str:
	return dumps({'message': 'Resources not found.'})

def isDynamicEndpoint(endpoint: str) -> dict:
	'''
	Classify endpoints into static and dynamic.
	'''
	dynamicEndpointCondition = r'\[[^:\[\]]+:[^:\[\]]+\]'
	result = {}
	result['count'] = 0
	result['parts'] = []
	convertedEndpoint = endpoint
	convertedEndpoint = f'^{convertedEndpoint}$'
	for part in refi(dynamicEndpointCondition, endpoint):
		tokens = part.group().replace('[', '').replace(']', '').split(':')
		result['count'] += 1
		result['parts'].append({})
		result['parts'][-1]['name'] = tokens[0]
		result['parts'][-1]['type'] = tokens[1]
		if tokens[1] == 'int': convertedEndpoint = convertedEndpoint.replace(part, '\\d+')
		elif tokens[1] == 'str': convertedEndpoint = convertedEndpoint.replace(part, '([^/]+)')
		else: raise ValueError('Unsupported type is entered in endpoint!')
	result['converted'] = convertedEndpoint
	return result

class BaseApplication:
	'''
	Base class of all applications.
	'''

	def __init__(self):
		self.routers = []
		self.currentEndpoint = {}

	def __del__(self):
		del self.routers
		del self.currentEndpoint

	def register(self, callable: Callable) -> Callable:
		self.routers[self.currentEndpoint['count']].append({})
		self.routers[self.currentEndpoint['count']][-1]['path'] = self.currentEndpoint['converted']
		self.routers[self.currentEndpoint['count']][-1]['call'] = callable
		return callable

	def route(self, path: str):
		self.currentEndpoint = isDynamicEndpoint(path)
		while len(self.routers) < self.currentEndpoint['count'] + 1:
			self.routers.append([])
		return self.register

	def find(self, path: str):
		for router in self.routers[0]:
			result = rfm(router['path'], path)
			if result:
				_callable = router['call']
				_status = '200 OK'
				break
		else: return '404 NOT FOUND', responseNotFound
		return _status, _callable

class WApplication(BaseApplication):
	'''
	Base class of WSGI applications.
	'''

	def __call__(self, environment: dict, callback: Callable) -> Iterator[bytes]:
		raise NotImplementedError('Functor must be implemented!')

class WApiJson(WApplication):
	'''
	This class supports API and JSON only.
	'''

	def __call__(self, environment: dict, callback: Callable) -> Iterator[bytes]:
		_status, _callable = self.find(environment['PATH_INFO'])
		_headers = [('Content-Type', 'application/json; charset=utf-8')]
		callback(_status, _headers)
		yield _callable().encode('utf-8')

class SApplication(BaseApplication):
	'''
	Base class of ASGI applications.
	'''

	async def __call__(self, scope: dict, receive: Callable, send: Callable):
		raise NotImplementedError('Asynchronous functor must be implemented!')

class SApiJson(SApplication):
	'''
	This class supports API only.
	'''

	def __init__(self):
		super().__init__()
		self.currentStart = {}
		self.currentBody = {}

	def __del__(self):
		del self.currentStart
		del self.currentBody
		super().__del__()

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

ZygoWApiJson = WApiJson
'''
Set another name of Application class.
'''

ZygoSApiJson = SApiJson
'''
Set another name of Application class.
'''

__all__ = []
__all__.append('ZygoWApiJson')
__all__.append('ZygoSApiJson')
