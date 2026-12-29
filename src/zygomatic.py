'''
프레임워크 메인 모듈
The main module of framework.
'''

from json import dumps, loads
from re import finditer as refi
from re import fullmatch as rfm
from warnings import warn
from typing import Callable, Iterator, Union, Type
from http import HTTPStatus
from wsgiref import simple_server

def seperatePath(path: str) -> list:
	'''
	URL 경로 슬래시 문자 기준으로 해당 문자 포함하여 분리하는 함수
	Seperate URL path based on slash character, including itself.
	'''
	result = []
	for c in path:
		if c == '/': result.append('')
		result[-1] += c
	return result

def parseQueryString(query: str) -> dict:
	'''
	쿼리 문자열 파싱하여 딕셔너리로 변환하는 함수
	Parse query string and convert to dictionary.
	'''
	return dict([[item for item in element.split('=')] for element in query.split('&')])

def dumpQueryString(target: dict) -> str:
	'''
	딕셔너리 키와 값으로 쿼리 문자열 생성하는 함수
	Generate query string using keys and values in dictionary.
	'''
	return '&'.join([f'{key}={value}' for key, value in target.items()])

def classifyEndpoint(endpoint: str) -> dict:
	'''
	URL 경로 대하여 정적/동적 여부 분류하는 함수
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
	애플리케이션 요청 공통 기반 클래스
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

	def setQuery(self, query: str):
		if self.method != 'GET': raise ValueError('Method of request must be `GET` if you want to set query!')
		self.query = parseQueryString(query)

	def getQuery(self, key: str) -> str:
		if self.method != 'GET': raise ValueError('Method of request must be `GET` if you want to get query!')
		if not 'query' in dir(self): raise NameError('Request does not have query data!')
		if not key in self.query.keys(): raise KeyError('Key of query data is not found!')
		return self.query[key]

	def setBody(self, body: Union[str, dict]):
		raise NotImplementedError('`setBody` method must be implemented!')

	def getBody(self) -> dict:
		if not self.method in ('POST', 'PUT'): raise ValueError('Method of request must be `POST` or `PUT` if you want to get body!')
		return self.body

class BaseResponse:
	'''
	애플리케이션 응답 공통 기반 클래스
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
	애플리케이션 공통 기반 클래스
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

class WRequest(BaseRequest):
	'''
	WSGI 애플리케이션 요청 중간 클래스
	Base class of WSGI application requests.
	'''
	pass

class WResponse(BaseResponse):
	'''
	WSGI 애플리케이션 응답 중간 클래스
	Base class of WSGI application responses.
	'''

	def setHeader(self, name: str, value: str):
		if name == 'Content-Length': raise ValueError('Setting content length is not allowed!')
		if name == 'Access-Control-Allow-Origin':
			message = 'We recommend you to call `setResourcePolicy` fuction than this function if you want to set SOP or CORS.'
			warn(message, UserWarning)
		self.headers[name] = value

	def setResourcePolicy(self, host: str = '*'):
		self.headers['Access-Control-Allow-Origin'] = host

class WApplication(BaseApplication):
	'''
	WSGI 애플리케이션 중간 클래스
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

class WApiRequest(WRequest):
	'''
	REST API JSON 데이터 처리용 WSGI 애플리케이션 요청 최종 클래스
	Final class of WSGI application requests for REST API and JSON.
	'''

	def setBody(self, body: dict):
		if not self.method in ('POST', 'PUT'): raise ValueError('Method of request must be `POST` or `PUT` if you want to set body!')
		self.body['type'] = 'JSON'
		self.body['data'] = body

class WApiResponse(WResponse):
	'''
	REST API JSON 데이터 처리용 WSGI 애플리케이션 응답 최종 클래스
	Final class of WSGI application responses for REST API and JSON.
	'''

	def __init__(self, status: HTTPStatus, body: dict):
		super().__init__(status, body)
		self.headers['Content-Type'] = 'application/json; charset=utf-8'

	def setHeader(self, name: str, value: str):
		if name == 'Content-Type': raise ValueError('Setting content type is not allowed!')
		super().setHeader(name, value)

	def setResourcePolicy(self, host: str = '*'):
		if host == '*':
			message = 'We recommend you not to allow all hosts for CORS if you are not operating public REST API service.'
			warn(message, UserWarning)
		super().setResourcePolicy(host)

	def getData(self) -> str:
		return dumps(self.body)

class WApiJson(WApplication):
	'''
	REST API JSON 데이터 처리용 WSGI 애플리케이션 최종 클래스
	Final class of WSGI applications for REST API and JSON.
	'''

	def __call__(self, environment: dict, callback: Callable) -> Iterator[bytes]:
		request = WApiRequest(environment['REQUEST_METHOD'], environment['PATH_INFO'])
		for key, value in environment.items():
			if key.startswith('HTTP_'):
				name = key.replace('HTTP_', '')
				request.setHeader(name, value)
		if environment['REQUEST_METHOD'] == 'GET' and environment['QUERY_STRING'] != '': request.setQuery(environment['QUERY_STRING'])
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

class WPageRequest(WRequest):
	'''
	서식 데이터 및 동적 웹 페이지 처리용 WSGI 애플리케이션 요청 최종 클래스
	Final class of WSGI application requests for form data and dynamic web page.
	'''

	def setBody(self, body: str):
		if not self.method in ('POST', 'PUT'): raise ValueError('Method of request must be `POST` or `PUT` if you want to set body!')
		self.body['type'] = 'FORM'
		self.body['data'] = parseQueryString(body)

class WPageResponse(WResponse):
	'''
	서식 데이터 및 동적 웹 페이지 처리용 WSGI 애플리케이션 응답 최종 클래스
	Final class of WSGI application responses for form data and dynamic web page.
	'''

	def __init__(self, status: HTTPStatus, body: str):
		super().__init__(status, body)
		self.headers['Content-Type'] = 'text/html; charset=utf-8'

	def setHeader(self, name: str, value: str):
		if name == 'Content-Type': raise ValueError('Setting content type is not allowed!')
		super().setHeader(name, value)

	def setResourcePolicy(self, host: str = '*'):
		if host == '*':
			message = 'We recommend you not to allow all hosts for CORS on dynamic web page.'
			message += ' It can be dangerous due to cross site request forgery attack.'
			warn(message, UserWarning)
		super().setResourcePolicy(host)

	def getData(self) -> str:
		return self.body

class SApplication(BaseApplication):
	'''
	ASGI 애플리케이션 중간 클래스
	Base class of ASGI applications.
	'''

	async def __call__(self, scope: dict, receive: Callable, send: Callable):
		raise NotImplementedError('Asynchronous functor must be implemented!')

class SApiJson(SApplication):
	'''
	REST API JSON 데이터 처리용 ASGI 애플리케이션 최종 클래스
	Final class of ASGI applications for REST API and JSON.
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
