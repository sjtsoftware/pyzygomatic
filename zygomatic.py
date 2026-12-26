'''
The main module of PyZygomatic.
'''

from json import dumps, loads
from re import finditer as refi
from re import fullmatch as rfm
from warnings import warn
from typing import Callable, Iterator, Union, Type
from http import HTTPStatus
from wsgiref import simple_server

def seperatePath(path: str) -> list:
	result = []
	for c in path:
		if c == '/': result.append('')
		result[-1] += c
	return result

def classifyEndpoint(endpoint: str) -> dict:
	'''
	Classify endpoints into static and dynamic.
	'''
	dynamicEndpointCondition = r'\[[^:\[\]]+:[^:\[\]]+\]'
	result = {}
	result['count'] = 0
	result['parts'] = []
	convertedEndpoint = endpoint
	convertedEndpoint = f'^{convertedEndpoint}$'
	seperated = seperatePath(endpoint)
	for part in refi(dynamicEndpointCondition, endpoint):
		raw = part.group()
		position = 0
		for i in range(len(seperated)):
			if seperated[i].replace('/', '') == raw:
				position = i
				break
		else: raise ValueError('Endpoint is changed? That is impossible!')
		tokens = raw.replace('[', '').replace(']', '').split(':')
		result['count'] += 1
		result['parts'].append({})
		result['parts'][-1]['name'] = tokens[0]
		result['parts'][-1]['type'] = tokens[1]
		result['parts'][-1]['position'] = position
		if tokens[1] == 'int': convertedEndpoint = convertedEndpoint.replace(raw, '\\d+')
		elif tokens[1] == 'str': convertedEndpoint = convertedEndpoint.replace(raw, '([^/]+)')
		else: raise ValueError('Unsupported type is entered in endpoint!')
	result['original'] = endpoint
	result['converted'] = convertedEndpoint
	return result

class BaseRequest:
	'''
	Base class of application requests.
	'''

	def __init__(self, method: str, path: str):
		self.method = method
		self.path = path
		self.headers = {}
		self.body = {}

	def __del__(self):
		del self.headers
		del self.body

	def getMethod(self) -> str:
		return self.method

	def getPath(self) -> str:
		return self.path

	def setHeader(self, name: str, value: str):
		nameTokens = name.split('_')
		tokenCount = len(nameTokens)
		for i in range(tokenCount):
			nameTokens[i] = nameTokens[i].lower().capitalize()
		realName = '-'.join(nameTokens)
		self.headers[realName] = value

	def getHeader(self, name: str) -> str:
		if not name in self.headers.keys():
			raise KeyError('Header name is not found!')
		return self.headers[name]

	def setBody(self, body: Union[str, dict]):
		raise NotImplementedError('`setBody` method must be implemented!')

	def getBody(self) -> dict:
		return self.body

class BaseResponse:
	'''
	Base class of application responses.
	'''

	def __init__(self, status: HTTPStatus, body: Union[str, dict]):
		self.status = status
		self.body = body
		self.headers = {}

	def __del__(self):
		del self.headers
		del self.body

	def getStatus(self) -> str:
		code: int = self.status.value
		message: str = self.status.phrase
		return f'{code} {message.upper()}'

	def getHeaders(self) -> list:
		return list(self.headers.items())

	def setHeader(self, name: str, value: str):
		raise NotImplementedError('`setHeader` method must be implemented!')

	def getData(self) -> str:
		raise NotImplementedError('`getData` method must be implemented!')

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
		if callable.__code__.co_argcount != self.currentEndpoint['count'] + 1:
			raise ValueError(f'The function must have {self.currentEndpoint["count"] + 1} argument(s) only!')
		self.routers[self.currentEndpoint['count']].append({})
		self.routers[self.currentEndpoint['count']][-1]['path'] = {}
		self.routers[self.currentEndpoint['count']][-1]['path']['original'] = self.currentEndpoint['original']
		self.routers[self.currentEndpoint['count']][-1]['path']['converted'] = self.currentEndpoint['converted']
		self.routers[self.currentEndpoint['count']][-1]['call'] = callable
		self.routers[self.currentEndpoint['count']][-1]['parts'] = self.currentEndpoint['parts']
		return callable

	def route(self, path: str):
		self.currentEndpoint = classifyEndpoint(path)
		while len(self.routers) < self.currentEndpoint['count'] + 1:
			self.routers.append([])
		return self.register

	def find(self, path: str) -> dict:
		execution = {}
		for router in self.routers:
			for target in router:
				result = rfm(target['path']['converted'], path)
				if result:
					execution['call'] = target['call']
					execution['parts'] = target['parts']
					return execution
		else:
			execution['call'] = self.responseNotFound
			execution['parts'] = []
			return execution

	@staticmethod
	def responseNotFound(request: Type[BaseRequest]) -> Type[BaseResponse]:
		raise NotImplementedError('`responseNotFound` method must be implemented!')

	def runTest(self, address: str = '127.0.0.1', port: int = 8080):
		raise NotImplementedError('`runTest` method must be implemented!')

class WApplication(BaseApplication):
	'''
	Base class of WSGI applications.
	'''

	def __call__(self, environment: dict, callback: Callable) -> Iterator[bytes]:
		raise NotImplementedError('Functor must be implemented!')

	def runTest(self, address: str = '127.0.0.1', port: int = 8080):
		if address != '127.0.0.1':
			message = 'We recommend you not to set address other than 127.0.0.1 if you are testing.'
			warn(message, UserWarning)
		if port == 80:
			message = 'We recommend you not to set port 80 if you are testing.'
			warn(message, UserWarning)
		message = 'We recommend you not to call this function if your application is in production.'
		warn(message, UserWarning)
		httpd = simple_server.make_server(address, port, self)
		try:
			httpd.serve_forever()
		except KeyboardInterrupt:
			httpd.server_close()

class WApiRequest(BaseRequest):
	'''
	This class supports API and JSON only.
	'''

	def setBody(self, body: dict):
		self.body['type'] = 'JSON'
		self.body['data'] = body

class WApiResponse(BaseResponse):
	'''
	This class supports API and JSON only.
	'''

	def __init__(self, status: HTTPStatus, body: dict):
		super().__init__(status, body)
		self.headers['Content-Type'] = 'application/json; charset=utf-8'

	def setHeader(self, name, value):
		if name == 'Content-Type': raise ValueError('Setting content type is not allowed!')
		elif name == 'Content-Length': raise ValueError('Setting content length is not allowed!')
		else: self.headers[name] = value

	def getData(self) -> str:
		return dumps(self.body)

class WApiJson(WApplication):
	'''
	This class supports API and JSON only.
	'''

	def __call__(self, environment: dict, callback: Callable) -> Iterator[bytes]:
		request = WApiRequest(environment['REQUEST_METHOD'], environment['PATH_INFO'])
		for key, value in environment.items():
			if key.startswith('HTTP_'):
				name = key.replace('HTTP_', '')
				request.setHeader(name, value)
		if environment['REQUEST_METHOD'] in ('POST', 'PUT'):
			data: bytes = environment['wsgi.input'].read()
			body = loads(data.decode())
			request.setBody(body)
		result = self.find(environment['PATH_INFO'])
		seperated = seperatePath(environment['PATH_INFO'])
		dynamicPositions = [part['position'] for part in result['parts']]
		keywordArguments = {}
		for i in range(len(seperated)):
			if i in dynamicPositions:
				j = dynamicPositions.index(i)
				if result['parts'][j]['type'] == 'int': keywordArguments[result['parts'][j]['name']] = int(seperated[i].replace('/', ''))
				elif result['parts'][j]['type'] == 'str': keywordArguments[result['parts'][j]['name']] = seperated[i].replace('/', '')
				else: raise ValueError('Type is changed? That is impossible!')
		response: WApiResponse = result['call'](request, **keywordArguments)
		callback(response.getStatus(), response.getHeaders())
		yield response.getData().encode()

	@staticmethod
	def responseNotFound(request: WApiRequest) -> WApiResponse:
		error = {}
		error['message'] = 'Resource not found. Check your request.'
		error['path'] = request.getPath()
		response = WApiResponse(HTTPStatus.NOT_FOUND, error)
		return response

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
Set another name of application class.
'''

ZygoWApiReq = WApiRequest
'''
Set another name of application request class.
'''

ZygoWApiResp = WApiResponse
'''
Set another name of application response class.
'''

ZygoSApiJson = SApiJson
'''
Set another name of application class.
'''

__all__ = []
__all__.append('ZygoWApiJson')
__all__.append('ZygoWApiReq')
__all__.append('ZygoWApiResp')
__all__.append('ZygoSApiJson')
