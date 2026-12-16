#Universal Devices
#MIT License
'''
    Common objects used throughout
'''
from typing import Any, List, Union
from .log import oadr3_log_critical
from .definitions import oadr3_alert_types, oadr3_reg_event_types, oadr3_cta2045_types
from .values_map import ValuesMap
from .descriptors import EventPayloadDescriptor
from .datetime_util import ISO8601_DT
from .config import OADR3Config
from datetime import datetime, timezone
import hashlib, os

# makes randomizeStart offsets differ between VENs, see OADR3Config.randomize_seed
_PROCESS_SEED = os.urandom(8).hex()

class IntervalPeriod(dict):
    """
    Defines temporal aspects of intervals.
    A duration of default PT0S indicates instantaneous or infinity, depending on payloadType.
    A randomizeStart of default null indicates no randomization.
    """
    def __init__(self, json_data):
        self.__update__(json_data)


    def __update__(self, json_data):
        try:
            super().__init__(json_data)
            if 'start' in self:
                if self['start'] is None or not isinstance(self['start'], str):
                    raise ValueError("start must be a string in time format or None")
            if 'duration' in self:
                if self['duration'] is not None and not isinstance(self['duration'], str):
                    raise ValueError("duration must be a string in duration format or None")
            if 'randomizeStart' in self:
                if self['randomizeStart'] is not None and not isinstance(self['randomizeStart'], str):
                    raise ValueError("randomizeStart must be a string in duration format or None")
        except Exception as ex:
            oadr3_log_critical(f"exception in IntervalPeriod:__init__: {ex}", True)

    def getStartTime(self):
        '''
            Returns the [local] start time as ISO8601_DT object 
        '''
        try:
            iso_date = self['start']
            return ISO8601_DT(iso_date)
        except Exception as ex:
            return None

    def getDuration(self):
        '''
            Returns the ISO formatted duration in seconds
        '''
        try:
            duration = self['duration']
            iso = ISO8601_DT(duration)
            return iso.toSeconds()*OADR3Config.duration_scale
        except Exception as ex:
            return None

    def getRandomizeStartBound(self)->float:
        '''
            Returns the randomizeStart range in seconds (scaled by duration_scale), 0 if none
        '''
        try:
            duration = self['randomizeStart']
            if not duration:
                return 0.0
            seconds = ISO8601_DT(duration).toSeconds()
            if seconds <= 0:
                return 0.0
            return seconds*OADR3Config.duration_scale
        except Exception as ex:
            return 0.0

    def getRandomizedStart(self, key:str)->float:
        '''
            Returns an offset in seconds, positive or negative, within the randomizeStart range.
            The same key always returns the same offset, so that the start times do not change
            every time the events are read again. key must identify the event and the draw
        '''
        bound = self.getRandomizeStartBound()
        if bound == 0 or not OADR3Config.randomize_start or OADR3Config.events_start_now:
            return 0.0
        seed = OADR3Config.randomize_seed or _PROCESS_SEED
        digest = hashlib.sha256(f"{seed}|{key}|{bound}".encode()).digest()
        unit = int.from_bytes(digest[:8], 'big') / 2**64
        return (2*unit - 1) * bound

#    def __repr__(self):
#        return (f"IntervalPeriod(start={self.start}, duration={self.duration}, "
#       f"randomizeStart={self.randomizeStart})")

class Interval(dict):
    """
    An object defining a temporal window and a list of valuesMaps.
    If intervalPeriod is present, it may set temporal aspects of the interval or override event.intervalPeriod.
    """
    def __init__(self, json_data, index:int, global_interval_period:IntervalPeriod , global_payload_descriptor:list, start_offset:float=0.0):
        '''
            index must start from 0
            start_offset is the randomizeStart offset in seconds that shifts this interval's start
        '''
        try:
            super().__init__(json_data)
            self.start_offset = start_offset
            self.global_interval_period = global_interval_period
            self.global_payload_descriptor = global_payload_descriptor
            self.index=0 if index < 0 else index
            self.interval_period, self.is_global_interval_period=self.__getIntervalPeriod()
        except Exception as ex:
            oadr3_log_critical(f"exception in interval: {ex}", True)

    def getId(self):
        try:
            return self['id'] 
        except Exception as ex:
            return None
    
    def getValues(self)->list:
        values=[]
        try:
            ip=self.interval_period
            if ip == None:
                oadr3_log_critical("need interval period", False)
                return values

            startTime:ISO8601_DT=ip.getStartTime()
            if self.start_offset:
                startTime = startTime.addSeconds(self.start_offset)
            duration=ip.getDuration()
            for pd in self['payloads']:
                if self.is_global_interval_period:
                    #if it's global, we have to multiply the duration by the index
                    abs_duration = duration * self.index
                    startTime = startTime.addSeconds(abs_duration)
                vms=ValuesMap.getNormalizedValuesMap(pd, startTime, duration, self.global_payload_descriptor)
                if vms:
                    values.extend(vms)
            return values
        except Exception as ex:
            return values

    def __getIntervalPeriod(self):
        ''' 
            returns the actual interval period + whether a global one (True) or local (False)
        '''
        local_interval_period = None
        try:
            local_interval_period = IntervalPeriod(self['intervalPeriod'])
        except Exception as ex:
            local_interval_period = None

        if local_interval_period == None:
            return self.global_interval_period, True 
            
        return local_interval_period, False 

#    def __repr__(self):
#        return (f"Interval(id={self.getId()}"
#                f"payloads={self.payloads})")

