"""
Hybrid Hyperion / stand-alone controller for Elliptec devices

One controller can have multiple stages connected.
These devices require a different address (0-15)


Note that all 'private' methods (starting with _) expect a valid address as argument.
And most other methods take address or serial number as input and checks if it is valid.


"""

import serial
from serial.tools.list_ports import comports as list_comports

try:
	from hyperion import logging
	from hyperion.controller.base_controller import BaseController
	_hyperion = True
except:
	_hyperion = False
	import logging
	# Copied basecontroller from Hyperion:
	class BaseController():
		""" General class for controller. Use it as parent of your (home-made) controller.

		"""
		def __init__(self, settings = {}):
			self.logger = logging.getLogger(__name__)
			self._is_initialized = False
			self._settings = settings

		# the next two methods are needed so the context manager 'with' works.
		def __enter__(self):
			return self

		def __exit__(self, exc_type, exc_val, exc_tb):
			self.logger.debug('_is_initialized state: {}'.format(self._is_initialized))
			if self._is_initialized:
				self.finalize()
			else:
				self.logger.warning('Exiting the with before initializing.')

		def initialize(self):
			""" Starts the connection to the device.

			"""
			self.logger.warning('Method used from the BaseController class')
			self.logger.info('Opening connection to device.')

		def finalize(self):
			""" This method closes the connection to the device.
			It is ran automatically if you use a with block

			"""
			self.logger.warning('Method used from the BaseController class')
			self.logger.info('Closing connection to device.')

		def idn(self):
			""" Identify command

			"""
			self.logger.warning('Method used from the BaseController class')
			self.logger.debug('Ask IDN to device.')
			return 'BaseController'

class ELLx(BaseController):
	"""
	Base class for Elliptec devices

	Parameters can be passed through settings dictionary (Hyperion style) or directly as keyword arguments.
	Direct keywords override the parameters in settings.
	If settings dictionary is passed, Hyperion framework is assumed and initialize has to be called (it is not called
	by __init__)
	The only mandatory parameter (either as keyword or in settings) is port which specified the COM port.

	:param settings: optional dictionary containing parameters
	:param kwargs: optional keyword arguments
	"""
	linear_stages = [7, 10, 17, 20]
	rotation_stages = [8, 14, 18]
	shutter_stages = [6, 9]


	status_codes = {0: 'OK, no error',
					1: 'Communication time out',
					2: 'Mechanical time out',
					3: 'Command error or not supported',
					4: 'Value out of range',
					5: 'Module isolated',
					6: 'Module out of isolation',
					7: 'Initializing error',
					8: 'Thermal error',
					9: 'Busy',
					10: 'Sensor Error (May appear during self test. If code persists there is an error)',
					11: 'Motor Error (May appear during self test. If code persists there is an error)',
					12: 'Out of Range (e.g. stage has been instructed to move beyond its travel range).',
					13: 'Over Current error'
					}

	class Info:
		"""
		Blank container object to hold stage info parameters.
		Once populated by ELLx.info() this object will contain the properties:
		model (str)
		serial (int)
		year (int)
		firmware (str)
		thread (str)
		hardware_release (int)
		pulses_per_unit (int)
		travel (int)
		"""


		def __init__(self):
			self.serial = None

		def __str__(self):
			return 'serial='+str(self.serial)

		__repr__ = __str__

	def __init__(self, settings = {}, **kwargs):
		# Detect if the user only specifies the port
		if type(settings) is str:
			settings = {'port': settings}
		settings.update(kwargs)  # To allow for direct keyword arguments:
		super().__init__(settings)  # runs the init of the base_controller class.
		self.logger = logging.getLogger(__name__)

		# Set default Serial parameters:
		if 'baudrate' not in self._settings:
			self._settings['baudrate'] = 9600
		if 'bytesize' not in self._settings:
			self._settings['bytesize'] = 8
		if 'stopbits' not in self._settings:
			self._settings['stopbits'] = 1
		if 'parity' not in self._settings:
			self._settings['parity'] = 'N'
		if 'timeout' not in self._settings:
			self._settings['timeout'] = 2
		# Check mandatory parameters
		if 'port' not in self._settings:
			raise TypeError('port is not defined')

		with_ftdi =  [p.device.upper() for p in list_comports() if p.manufacturer.upper() == 'FTDI']
		if self._settings['port'].upper() not in with_ftdi:
			self.logger.warning('Specified port {} does not have FTDI controller as expected. These ports do: {}'.format(self._settings['port'].upper(), with_ftdi))

		# Initialize stages dict with empty Info objects:
		self.stages_info = {}

		# Initialize dict that will hold position values for the stages
		self._pos = {}
		self._moved = {}

		self._buffer = ''  # variable to hold partial buffer lines

		# Only initialize immediately if not in Hyperion framework:
		if not _hyperion:
			self.initialize()

	def initialize(self):
		try:  # connect to the device
			self.ser = serial.Serial(self._settings['port'],
									 baudrate=self._settings['baudrate'],
									 bytesize=self._settings['bytesize'],
									 stopbits=self._settings['stopbits'],
									 parity=self._settings['parity'],
									 timeout=self._settings['timeout'])

		except serial.SerialException as e:
			self.logger.error('Failed to connect Elliptec device on {}'.format(self._settings['port']))
			raise e

		self.ser.readline()

		self._is_initialized = True  # set initialized flag

		if not self.verify_stages():
			stages = self.scan_for_stages()
			for ser, addr in stages.items():
				if ser in self._settings['stages']:
					self._settings['stages'][ser]['address'] = addr
				else:
					self._settings['stages'][ser] = {'address': addr, 'name': 'ELL'+self.stages_info[addr].model}
			for ser, dic in self._settings['stages'].items():
				if ser not in stages:
					self.logger.warning('Stage with serial {} not found'.format(ser))
					del self._settings['stages'][ser]

	# i1 req_motorinfo
	# f1 set_fwp_motor
	# b1 set_bwp_motor
	# s1 req_searchfreq_motor
	# c1 req_scancurrentcurve

	# us req_save_user_data
	# e1 energize_motor
	# h1 halt_motor
	# is isolate device (make it not respond for # minutes)

	# buttons

	# only for ELL3 series motorized fiber polarizer devices
	# t1,t2,t3 set paddle drive time
	# a1,a2,a3 paddle_move_abs
	# r1,r2,r3 paddle_move_rel

	# only for ELL4
	# ms motion stop

	def __check_connected(func):
		"""
		This is a private decorator that can be applied to other methods. It checks if the controller is initialized and
		prints an error if it isn't.
		"""
		def wrapper(*args, **kwargs):
			if not args[0]._is_initialized:
				args[0].logger.error('Elliptec controller is not initialized')
			else:
				return func(*args, **kwargs)
		return wrapper

	@__check_connected
	def verify_stages(self):
		"""
		Verifies if the dictionary of stage_addresses in the setting dictionary is correctly linking serial numbers to addresses.
		While verifying it updates internal stages_info dictionary.
		It returns True only if all stages are verified.

		:return: bool (True is all stages are correct)
		"""
		if 'stages' not in self._settings:
			return False
		else:
			stages = self._settings['stages']
			verified = True
			for serial, dic in stages.items():
				if 'address' not in dic:
					return False
				address = dic['address']
				if type(address) is not int or address<0 or address>15:
					self.logger.warning('Address (for serial: {}) should be int in range [0, 15], not: {}'.format(serial, address))
					return False
				resp = self.info(address)  # Note that this line also updates self.stages_info dict
				if resp != serial:
					verified = False
					self.logger.warning('Found {} on address {} instead of serial {}'.format(resp, address, serial))
			return verified

	@__check_connected
	def scan_for_stages(self, start=0, end=5, num=None):
		"""
		Scan the range of addresses for stages.
		Updates the stages_info dict when stages are found.
		If optional argument num is specified the method will quit searching after num stages are found.
		Returns a dictionary of the serial address pairs that were found

		:param start: (int) start address to test (optional, defaults to 0)
		:param end: (int) end address to test (optional, defaults to 15)
		:param num: (int) number stages to expect (optional, defaults to None)
		:return: (dict) serial numbers as keys and addresses as values
		"""
		self.logger.debug('Scanning addresses [{}, {}] for {}stages'.format(start, end, [str(num)+' ', ''][num is None]))
		if not num:
			num = 16
		found = {}  # This will hold serial -> address dict
		# Temporarily reduce timeout to save time while scanning.
		# testing it in practice will have to reveal if this should be removed
		# if self.ser.timeout < 0.5:
		# 	if self.ser.timeout = 0.5
		for addr in range(start, end+1):
			serial = self.info(addr)  # Note that this line also updates stages_info dict
			if serial:
				found[serial] = addr
				self.logger.info('Found serial {} at address {}'.format(serial, addr))
				num -= 1
				if num == 0:
					break
		self.ser.timeout = self._settings['timeout']  # reset the serial timeout
		return found

	@__check_connected
	def info(self, address):
		"""
		Retrieves information of stage on given address.
		Updates the stages_info dict or removes address if nothing found on address.
		Returns the serial number or None if nothing found on address.

		:param address: int in range [0, 15]
		:return: (int) serial number
		"""
		self._send(address, 'in')
		resp = self._read_command(address, 'IN', ['b', 'S8', 'S4', 'S2', 'b', 'w', 'd'], n_tries=1)
		if not resp:
			if address in self.stages_info:
				del self.stages_info[address]
			return None
		else:
			info = self.Info()
			info.model, serial, year, FW, HW_rel, info.travel, info.pulses_per_unit = resp
			info.year = int(year)
			info.serial = int(serial)
			info.firmware = FW[0] + '.' + FW[1]
			if HW_rel & 128:  # get "left-most" bit
				info.thread = 'imperial'
			else:
				info.thread = 'metric'
			info.hardware_release = HW_rel & 127  # the remaining bits
			self.stages_info[address] = info  # overwrite the key
			return info.serial

	def finalize(self):
		"""Finalizes the object (disconnects from the COM port)"""
		self.ser.close()
		self._is_initilaized = False

	close = finalize  # Add an alias

	@__check_connected
	def change_address(self, new_address, old_address=None, serial=None):
		addr = self.__get_address(old_address, serial)
		if addr is None:
			return
		if new_address == addr:
			self.logger.warning('Trying to change address {} to {}'.format(addr, new_address))
			return
		old_serial = self.stages_info[addr].serial
		if new_address in self.stages_info.keys():
			self.logger.error('New address {} is already occupied by stage with serial number {}'.format(new_address, self.stages_info[new_address].serial))
		else:
			print(addr, new_address)
			self._send(addr, 'ca{:1X}'.format(new_address))
			resp = self._read()
			if resp and int(resp[0])==new_address:
				if self.info(new_address):  # this adds the info to the new key
					del self.stages_info[addr]  # this removes it on the old key
					self._settings['stages'][old_serial]['address'] = new_address
				else:
					self.logger.error("Unexpected error! I didn't think I need to catch this. The if-statements say something different")
			else:
				self.logger.warning('Address change failed')

	def __get_address(self, address=None, serial=None):
		"""
		Private method that returns address:
		If address not specified, it tries to convert serial. If that fails print error and return None.
		If both address and serial are specified, serial is ignored.
		If address is incorrect an error message is printed and None is returned.
		If nothing is specified, it returns the lowest known address (if no address is known it returns None)

		NEW FUNCTIONALITY: GROUPS

		"""
		addr = None
		mult_addr = None
		if address is None:
			if serial is None:
				if len(self.stages_info.keys()):
					addr = min(self.stages_info.keys())
				else:
					self.logger.error('No stage connected')
			elif serial in self._settings['stages']:
				if 'address' in self._settings['stages'][serial]:
					addr = self._settings['stages'][serial]['address']
				else:
					self.logger.error('Address not specified in settings for serial: {}'.format(serial))
			else:
				self.logger.error('Unknown serial')
		elif address in self.stages_info.keys():
			addr = address
		else:
			self.logger.error('Unknown address')
		return addr

	@__check_connected
	def _send(self, addr, command, data=''):
		"""
		Send a command to a specific address. With optional data.

		:param address: (int)) address in range [0, 15]
		:param command: (str) see device manual
		:param data: (str) see device manual (optional)

		seealso:: send
		"""
		if addr is not None:
			self.ser.reset_input_buffer()  # make sure serial input buffer is empty
			self.ser.write('{:1X}{}{}'.format(addr, command, data).encode('ascii'))

	def send(self, command, data='', address=None, serial=None):
		"""
		Send a command with optional data to an address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.

		:param command: (str) see manual
		:param data: (str) see manual (optional)
		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		"""
		addr = self.__get_address(address, serial)
		self._send(addr, command, data)

	def _process_serial_buffer(self):
		# Idea is to keep internal memory of stage positions and update those every time the serial
		# buffer is read out.
		lines = self.ser.readlines()
		if not lines:
			return None, None, None
		if self._buffer:
			lines[0] = self._buffer+lines[0]
			self._buffer = ''
		if lines[-1][-2] != b'\r\n':
			self._buffer = lines.pop(-1)
			if not lines:
				return None, None, None
		cmds = []
		for line in lines:
			addr = int(line[0], 16)
			cmd = line[1:3]
			data = line[3:-2]
			cmds.append(cmd)
			if cmd in ['PO', 'BO', 'HO', 'GJ']:
				dat = self._convert_data(data, 'l')
			elif cmd in ['GS', 'BS', 'GV']:
				dat = self._convert_data(data, 'b')
			elif cmd == 'IN':
				dat = self._convert_data(data, ['b', 'S8', 'S4', 'S2', 'b', 'w', 'd'])
			elif cmd in ['I1', 'I2', 'I3']:
				dat = self._convert_data(data, ['c', 'c', 'w', 'w', 'w', 'w', 'w'])
			elif cmd in ['P1', 'P2', 'P3']:
				self.logger.warning('P# command for ELL3 are not implemented')
				dat = data
			elif cmd in ['C1', 'C2', 'C3']:
				self.logger.warning('C# commands are not implemented')
				dat = data
			else:
				self.logger.warning('command {} is not implemented'.format(cmd))
				dat = data

			if cmd in ['PO', 'BO']:
				self._pos[addr] = dat
				self._moved[addr] = True
		return addr, cmd, data


	@__check_connected
	def _read(self):
		"""
		Reads from device until termination characters are found (or timeout occurs).
		Returns byte-string without termination characters

		:return: (str) reponse from device

		seealso:: read
		"""
		return self.ser.read_until(b'\r\n')[0:-2].decode('ascii')

	@__check_connected
	def read(self):
		"""
		Reads from device until termination characters are found (or timeout occurs), splits response into address,
		command and data and returns all three.

		:return: (int) address, (str) command, (str) data
		"""
		msg = self._read()
		if not msg:
			self.logger.warning('No response from device')
			return None, None, None
		address = int(msg[0], 16)
		command = msg[1:3]
		data = msg[3:]
		return address, command, data

	@__check_connected
	def _read_command(self, addr, command, format_sequence, n_tries=1):
		"""
		Reads from device until a specific command is detected or until it received iteration_timeout invalid responses.
		See also _convert_data for the format_sequence

		Note: if n_tries == 1, it returns None when GS command is returned instead of expected command

		:param command: (str) see device manual
		:param format_sequence: list of strings
		:param address: (int) in range [0, 15]
		:param iteration_timeout: (int) number of times to try before returning None (optional, defaults to 4)
		:return: tuple of all the interpreted values

		seealso:: _convert_data
		"""
		for n in range(n_tries):
			address, cmd, data = self.read()
			if addr == address and cmd == command:
				return self._convert_data(data, format_sequence)
			if cmd == 'GS':
				err = int(data, 16)
				if err>0 and err in self.status_codes:
					self.logger.warning(self.status_codes[err])
				elif err:
					self.logger.warning('Unknown error code: {}'.format(err))
				if err == 12:
					return
				if n_tries == 1:
					return None
		self.logger.error('No valid response after {} tries'.format(n_tries))

	def _convert_data(self, data, format_sequence):
		"""
		Interprets data received from device according to format_sequence. Splits it and returns it as a tuple.
		The possible formats are:
		word   interprets 4 hex symbols as an unsigned 16bit integer
		short  interprets 4 hex symbols as an signed 16bit integer
		dword  interprets 8 hex symbols as an unsigned 32bit integer
		long   interprets 8 hex symbols as an signed 32bit integer
		char   interprets 1 symbols as a byte an converts to integer value
		S#	   interprets # symbols to a string of # characters long
		byte   interprets 2 hex symbols as a byte an converts to integer value
		Specifying the first letter of the format is sufficient.

		:param data: (str) data from device
		:param format_sequence: list of strings
		:return: tuple of all the interpreted values
		"""
		p = 0
		out = []
		if type(format_sequence) is str:
			single = True
			format_sequence = [format_sequence]
		else:
			single = False
		for frmt in format_sequence:
			if frmt[0] == 'w':  # word (uint16)
				out.append(int(data[p:p+4], 16))
				p += 4
			elif frmt[0] == 's':  # short (int16)
				u = int(data[p:p + 4], 16)
				out.append(-(u & 0x8000) | (u & 0x7FFF))  # convert unsigned int to int
				p += 4
			elif frmt[0] == 'd':  # dword (uint32)
				out.append(int(data[p:p+8], 16))
				p += 8
			elif frmt[0] == 'l':  # long (int32)
				u = int(data[p:p + 8], 16)
				out.append(-(u & 0x80000000) | (u & 0x7FFFFFFF))  # convert unsigned int to int
				p += 8
			elif frmt[0] == 'c':  # "single char" (one symbol) is converted to int
				out.append(int(data[p], 16))
				p += 1
			elif frmt[0] == 'S':
				l = int(frmt[1:])
				out.append(data[p:p+l])
				p += l
			elif frmt[0] == 'b':  # "byte" (two hex symbols) is converted to int
				out.append(int(data[p:p+2], 16))
				p += 2
			else:
				self.logger.warning("'{}' is not a known format type".format(frmt))
			if p > len(data):
				self.logger.warning('Format sequence is longer than data')
		if single:
			out = out[0]
		return out

	@__check_connected
	def home(self, address=None, serial=None):
		"""
		Home a stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position in default units (mm for metric linear stage)
		"""
		addr = self.__get_address(address, serial)
		return self._send_and_read_value(addr, 'ho0', 'PO')
		# if addr is not None:
		# 	self._send(addr, 'ho0')
		# 	return self.__read_units(addr)

	@__check_connected
	def _get_home_offset(self, address=None, serial=None):
		"""
		Return the home offset of a stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position in default units (mm for metric linear stage)
		"""
		addr = self.__get_address(address, serial)
		return self._send_and_read_value(addr, 'go', 'HO')
		# if addr is not None:
		# 	self._send(addr, 'go')
		# 	return self.__read_units(addr, 'HO')

	@__check_connected
	def _set_home_offset(self, position, address=None, serial=None):
		"""
		BE CAREFUL WITH THIS METHOD!
		NOT VERIFIED THAT OFFSET CAN BE SUCH THAT NEW RANGE ALLOWS PUSHING THE STAGE 'OFF'
		Change the home offset a stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		For linear stages (tested on model ELL17) it's possible to move the home offset a bit, but the range stays the
		same. The allowed values for linear stages is limited by this method to values between [0.2, 3.8], because
		values outside of that range did not seem safe (at time of development).
		Status code is returned. Should be 0.

		:param position: (float) new position with respect to absolute minimum
		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (int) status code
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			if e.stages_info[0].model in self.linear_stages:
				if position < 0.2:
					self.logger.warning('Overriding requested home offset with 0.2')
					position = 0.2
				elif position > 3.8:
					self.logger.warning('Dangerously high offset. Overriding requested home offset with 3.8')
					position = 3.8
			self._send(addr, 'so' + self._signed_to_hex(int(position * self.stages_info[addr].pulses_per_unit), 'l'))
			return self._read_command(addr, 'GS', 'b')

	@__check_connected
	def _send_and_read_value(self, addr, send_cmd, receive_cmd, send_value=None):
		"""
		Send command with optional value and convert received message as value.

		:param addr: (int) address in range [0, 15]
		:param send_cmd: (str) command to send
		:param receive_cmd: (str) command to be received
		:param send_value: (float) value in stage units (optional, depends on send_cmd)
		:return: (float) value converted using stage units
		"""
		if addr is not None:
			if isinstance(send_value, (float, int)):
				val = self._signed_to_hex(int(send_value * self.stages_info[addr].pulses_per_unit), 'l')
			else:
				val = ''
			self._send(addr, send_cmd, val)
			resp = self._read_command(addr, receive_cmd, 'l')
			if resp is not None:
				return resp / self.stages_info[addr].pulses_per_unit

	@__check_connected
	def pos(self, address=None, serial=None):
		"""
		Return position of stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position
		"""
		addr = self.__get_address(address, serial)
		return self._send_and_read_value(addr, 'gp', 'PO')
		# if addr is not None:
		# 	self._send(addr, 'gp')
		# 	return self.__read_units(addr)

	def _check_abs_range(self, addr, position):
		""" Forces position inside valid travel range and returns it. Assumes addr is valid"""
		if 0 <= position <= self.stages_info[addr].travel:
			return position
		else:
			self.logger.warning('Requested position is outside allowed travel range: moving to {}'.format(position))
			if position < 0:
				return 0
			else:
				return self.travel

	@__check_connected
	def move_abs(self, position, address=None, serial=None):
		"""
		Move stage specified by address or a serial number to absolute position.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		Forces position to be in allowed travel range.

		NOTE: WHEN ADDING ROTATION STAGES IN THE FUTURE, IT MIGHT BE GOOD TO REVIEW THE RANGE/LIMIT HANDLING OF THIS METHOD

		:param position: (float) new position
		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			position = self._check_abs_range(addr, position)
			return self._send_and_read_value(addr, 'ma', 'PO', position)
			# self._send(addr, 'ma'+self._signed_to_hex(int(position * self.stages_info[addr].pulses_per_unit), 'l'))
			# return self.__read_units(addr)

	def _move_to_nearest_limit(self, addr):
		nearest = [0, self.stages_info[addr].travel][round(self.pos(addr) / self.stages_info[addr].travel)]
		return self.move_abs(nearest, addr)

	@__check_connected
	def move_rel(self, delta_position, address=None, serial=None):
		"""
		Move stage specified by address or a serial number to absolute position.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		Note: If trying to exceed the travel range, a warning is printed and it moves to the edge of the range.

		NOTE: WHEN ADDING ROTATION STAGES IN THE FUTURE, IT MIGHT BE GOOD TO REVIEW THE RANGE/LIMIT HANDLING OF THIS METHOD

		:param delta_position: (float) new position
		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			resp = self._send_and_read_value(addr, 'mr', 'PO', delta_position)
			if resp is None:
				return self._move_to_nearest_limit(addr)
			else:
				return resp
			#
			#
			# self._send(addr, 'mr'+self._signed_to_hex(int(delta_position * self.stages_info[addr].pulses_per_unit), 'l'))
			# resp = self._read_command(addr, 'PO', 'l')
			# if resp is None:
			# 	self.logger.info('Moving to edge of range instead')
			# 	if delta_position < 0:
			# 		return self.move_abs(0)
			# 	else:
			# 		return self.move_abs(self.stages_info[addr].travel)
			# else:
			# 	return resp / self.stages_info[addr].pulses_per_unit

	def jog_size(self, address=None, serial=None):
		"""
		Return the jog size of the stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (float) position
		"""
		addr = self.__get_address(address, serial)
		return self._send_and_read_value(addr, 'gj', 'GJ')
			# # # self._send('js')
			# # # return self.__read_units(addr, 'GJ')

	def set_jog_size(self, value, address=None, serial=None):
		"""

		:param value:
		:param address:
		:param serial:
		:return:
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			value = self._check_abs_range(addr, value)
			self._send(addr, 'sj'+self._signed_to_hex(int(value * self.stages_info[addr].pulses_per_unit), 'l'))

	def jog_fw(self, address=None, serial=None):
		addr = self.__get_address(address, serial)
		if addr is not None:
			resp = self._send_and_read_value(addr, 'fw', 'PO')
			if resp is None:
				return self._move_to_nearest_limit(addr)
			else:
				return resp
		# if addr is not None:
		# 	return self._send_and_read_value(addr, 'fw', 'PO')

	def jog_bw(self, address=None, serial=None):
		addr = self.__get_address(address, serial)
		if addr is not None:
			resp = self._send_and_read_value(addr, 'bw', 'PO')
			if resp is None:
				return self._move_to_nearest_limit(addr)
			else:
				return resp

	def velocity(self, address=None, serial=None):
		addr = self.__get_address(address, serial)
		if addr is not None:
			self._send(addr, 'gv')
			return self._read_command(addr, 'GV', 'b')

	def set_velocity(self, percent, address=None, serial=None):
		percent = int(percent)
		if percent < 45:
			self.logger.warning('Depending on the load setting velocity lower than 45% might stall the device.')
		if percent < 1:
			self.logger.warning('Percentage < 1. Using 1% instead.')
			percent = 1
		elif percent > 100:
			self.logger.warning('Percentage < 1. Using 100% instead.')
			percent = 100
		addr = self.__get_address(address, serial)
		if addr is not None:
			self._send(addr, 'sv{:02X}'.format(percent))
			return self._read_command(addr, 'GV', 'b')


	def set_group(self, addresses=None, serials=None):
		"""

		Note: the first address returned in the list is always the group address
		Note: returns None if an invalid address or serial was specified

		:param addresses:
		:param serials:
		:return: (list) if (int) addresses
		"""

		if type(addresses) is list:
			addrs = [ad for ad in addresses if ad in self.stages_info]
			missing = set(addresses) - set(addrs)
			if missing:
				self.logger.error('Invalid adresses while grouping: {}'.format(missing))
				return None
		elif type(serials) is list:
			addrs = []
			missing = {}
			for ser in serials:
				addr = self.__get_address(serial=ser)
				if addr is None:
					missing.add(ser)
				else:
					addrs.append(addr)
			if missing:
				self.logger.error('Invalid serial numbers while grouping: {}'.format(missing))
				return None
		for ad in addrs[1:]:
			self._send(ad, 'ga{:1X}'.format(addrs[0]))
		return addrs

	def sync_move_abs(self, position, addresses=None, serials=None):
		addrs = self.set_group(addresses, serials)
		if addrs is None:
			return
		max_pos = position
		min_pos = position
		for addr in addrs:
			min_pos = max(min_pos, 0)
			max_pos = min(max_pos, self.stages_info[addr].travel)
		if min_pos != position:
			self.logger.warning('{} too low, using combined lower limit {}')

	@__check_connected
	def status(self, address=None, serial=None, translate=True):
		"""
		Request status of stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		Returns the code if translate=False, returns a string if translate=True (default).

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:param translate: (bool) Print in human readable form (optional, defaults to True)
		:return: (int) or (str)
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			self._send(addr, 'gs')
			stat = self._read_command(addr, 'GS', 'b')
			if not translate:
				return stat
			else:
				if stat in self.status_codes:
					return self.status_codes[stat]
				else:
					return 'Unknown status code {}'.format(stat)

	def _signed_to_hex(self, signed_integer, format):
		"""
		Convert integer to hexadecimal string.
		format can be:
		'long'   converts signed_integer to 8 hex symbols representing signed 32bit integer
		'short'  converts signed_integer to 4 hex symbols representing signed 16bit integer

		:param signed_integer: (int)
		:param format: (str)
		:return: (str)
		"""

		if format[0] == 'l':
			return '{:08X}'.format((signed_integer & 0x80000000) | (signed_integer & 0x7FFFFFFF))
		elif format[0] == 's':
			return '{:04X}'.format((signed_integer & 0x8000) | (signed_integer & 0x7FFF))
		else:
			self.logger.error('Unknown format for converting signed integer to hexadecimal')

	def _stop(self, address):
		"""
		Stop stage on given address and return status code.
		If reply is 0 stage should be stopped and ready.
		According to the device manual stop is used to abort optimization or cleaning process.

		:param address: integer in range [0, 15]
		:return: error code (int)
		"""
		self._send(address, 'st')
		return self._read_command(address, 'GS', 'b')

	def stop(self, address=None, serial=None):
		"""
		Send stop command to a stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		According to the device manual stop is used to abort optimization or cleaning process.

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return: (int) status-code
		"""
		addr = self.__get_address(address, serial)
		if addr is not None:
			return self._stop(addr)

	def stop_all(self):
		"""
		Sends stop command to all 16 addresses.
		According to the device manual stop is used to abort optimization or cleaning process.
		Followed by stop and ask command to known stages.
		Returns the number of stages that did not respond with 0 (=ok).
		Meaning this method should reply 0 if everything is good.

		:return: (int) number of stages that did not respond with 0 (=ok)
		"""
		for addr in range(16):
			self._send(addr, 'st')
		resp = 0
		for addr in self.stages_info.keys():
			resp += max(1, self._stop(addr))
		return resp

	@__check_connected
	def clean(self, address=None, serial=None):
		"""
		Start cleaning procedure of stage specified by address or a serial number.
		If both are specified address is used. Checks if the address or serial is valid.
		If neither address nor serial is specified it sends to the lowest valid address.
		NOTE: CLEANING CAN TAKE SEVERAL MINUTES. (the stop method could be used to abort)

		:param address: (int) address in range [0, 15] (optional)
		:param serial: (int) serial number (optional)
		:return:
		"""
		self.send('cm', address, serial)

if __name__ == '__main__':

	# An example of non-hyperion
	e = ELLx('COM5', stages={11700127:{'address':0}})
	if not e._is_initialized:
		e.initialize()




