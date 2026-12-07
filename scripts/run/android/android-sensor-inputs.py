#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply ordinary, recorded sensor inputs to this run's owned emulator console."""
import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import socket

HEADINGS = ('0', '45', '90', '180', '270')
MAGNETIC = {'0': [0.0,20.0,-40.0], '45': [-20.0,20.0,-40.0],
            '90': [-20.0,0.0,-40.0], '180': [0.0,-20.0,-40.0], '270': [20.0,0.0,-40.0]}


def settings_for(heading):
    if heading not in HEADINGS: raise ValueError('Invalid compass direction')
    return [('acceleration',[0.0,0.0,9.81]), ('magnetic-field',MAGNETIC[heading])]


def validate_record(record, request_sha256, heading, port=5582):
    if (record.get('status') != 'applied-and-readback-verified' or record.get('heading') != heading
            or record.get('profile') != 'api21-compass' or record.get('port') != port
            or record.get('host') != '127.0.0.1' or record.get('host_process_request_sha256') != request_sha256):
        raise ValueError('Compass sensor input receipt differs from the owned case')
    settings = record.get('settings', [])
    expected = settings_for(heading)
    if len(settings) != len(expected): raise ValueError('Missing compass input readback')
    for item, (sensor, chosen) in zip(settings, expected):
        if item.get('sensor') != sensor or item.get('chosen') != chosen:
            raise ValueError('Wrong compass input vector')
        for key in ('before', 'after'):
            values = item.get(key, [])
            if len(values) != 3 or not all(type(v) in (int,float) and math.isfinite(v) for v in values):
                raise ValueError('Invalid compass input readback')
        if any(abs(a-b)>0.001 for a,b in zip(item['after'],chosen)):
            raise ValueError('Compass input was not read back')


def apply(directory, request_sha256, profile='api10', heading='45', output=None, token_file=None):
    directory=Path(directory).resolve()
    output=Path(output).resolve() if output else directory
    if profile not in ('api10','api21-compass'): raise ValueError('Invalid sensor fixture profile')
    if profile == 'api10' and heading != '45': raise ValueError('The API10 fixture uses heading45')
    chosen_settings=settings_for(heading)
    raw=(directory/'host-process-request.json').read_bytes()
    request_sha=hashlib.sha256(raw).hexdigest()
    request=json.loads(raw)
    owner=json.loads((directory/'host-process-owner.json').read_text())
    if (request_sha!=request_sha256 or owner['request_sha256']!=request_sha
            or owner['run_id']!=request['run_id'] or not owner['contained_before_start']):
        raise ValueError('Sensor inputs do not match the owned launch')
    if any((directory/name).exists() for name in ('host-process-exit.json','host-process-stop.json')):
        raise ValueError('The owned emulator is no longer an active run')
    arguments=request['arguments']
    if arguments.count('-port')!=1:
        raise ValueError('Expected one explicit emulator console port')
    port=int(arguments[arguments.index('-port')+1])
    if port != (5580 if profile == 'api10' else 5582):
        raise ValueError('Sensor fixture requires its owned profile port')

    record={'schema_version':1,'fixture':'nonparallel-compass-v1','host':'127.0.0.1','port':port,
            'host_process_request_sha256':request_sha,'applied_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'settings':[],'transcript':[]}
    if profile == 'api21-compass': record.update(profile=profile,heading=heading)
    def reply(stream):
        lines=[]
        for _ in range(128):
            line=stream.readline(4097)
            if not line or len(line)>4096:
                raise ValueError('Incomplete emulator console response')
            text=line.decode('utf-8',errors='replace').strip()
            lines.append(text)
            if text=='OK': return lines
            if text.startswith('KO'): raise ValueError('Emulator console rejected command: '+text)
        raise ValueError('Emulator console response exceeded128 lines')

    def command(stream,text):
        stream.write((text+'\n').encode('ascii'))
        stream.flush()
        lines=reply(stream)
        record['transcript'].append({'command':text,'response':lines})
        return lines

    def vector(lines,name):
        found=[re.fullmatch(r'\s*'+re.escape(name)+r'\s*=\s*(.*?)\s*',line) for line in lines]
        found=[match.group(1) for match in found if match]
        if len(found)!=1: raise ValueError('Missing sensor readback for '+name+': '+repr(lines))
        values=[float(value) for value in found[0].split(':')]
        if len(values)!=3 or not all(math.isfinite(value) for value in values):
            raise ValueError('Invalid sensor vector: '+name)
        return values

    try:
        with socket.create_connection(('127.0.0.1',port),timeout=3) as connection:
            connection.settimeout(3)
            with connection.makefile('rwb') as stream:
                banner=reply(stream)
                if not any('Android Console' in line for line in banner):
                    raise ValueError('The owned port did not identify an Android console')
                if any('authentication required' in line.lower() for line in banner):
                    if profile == 'api10':
                        raise ValueError('This legacy console fixture does not handle an authenticated console')
                    token_path=Path(token_file) if token_file else Path.home()/'.emulator_console_auth_token'
                    token=token_path.read_text(encoding='ascii').strip()
                    if not re.fullmatch(r'[A-Za-z0-9_-]{1,256}',token):
                        raise ValueError('Invalid emulator console token file')
                    stream.write(('auth '+token+'\n').encode('ascii'));stream.flush()
                    reply(stream)
                    record['console_authenticated']=True
                record['banner']=banner
                for name,chosen in chosen_settings:
                    before=vector(command(stream,'sensor get '+name),name)
                    command(stream,'sensor set '+name+' '+':'.join(map(str,chosen)))
                    after=vector(command(stream,'sensor get '+name),name)
                    if any(abs(actual-wanted)>0.001 for actual,wanted in zip(after,chosen)):
                        raise ValueError('Sensor input readback differs: '+name)
                    record['settings'].append({'sensor':name,'before':before,'chosen':chosen,'after':after})
        record['status']='applied-and-readback-verified'
        (output/'native-sensor-inputs.json').write_text(json.dumps(record,indent=2)+'\n')
        return record
    except Exception as error:
        record['status']='failed'
        record['error']=str(error)
        (output/'native-sensor-console-failed.json').write_text(json.dumps(record,indent=2)+'\n')
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--request-sha256',required=True)
    parser.add_argument('--profile',choices=('api10','api21-compass'),default='api10')
    parser.add_argument('--heading',choices=HEADINGS,default='45')
    parser.add_argument('--output-directory',type=Path)
    parser.add_argument('--console-token-file',type=Path)
    args=parser.parse_args(argv)
    apply(args.directory,args.request_sha256,args.profile,args.heading,args.output_directory,args.console_token_file)
    print('Native sensor vectors applied and read back for heading'+args.heading)


if __name__ == '__main__':
    main()
