"""Read and identify rollback events emitted by Windows Installer for this package."""
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


NAMESPACE = {'e': 'http://schemas.microsoft.com/win/2004/08/events/event'}
PRODUCT = 'Immich Folder Watch Rust Successor Trial (x64)'
TRIAL_ERROR = 'Requested private successor rollback after InstallExecute.'


def installer_xml():
    query = [Path(os.environ['SystemRoot'])/'System32/wevtutil.exe', 'qe', 'Application',
             "/q:*[System[Provider[@Name='MsiInstaller']]]", '/c:48', '/rd:true', '/f:xml', '/uni:true']
    raw = subprocess.check_output(query, timeout=30)
    return ('<events>' + raw.decode('utf-16').lstrip('\ufeff') + '</events>').encode('utf-8')


def records(raw):
    result = []
    for event in ET.fromstring(raw):
        system = event.find('e:System', NAMESPACE)
        if system.find('e:Provider', NAMESPACE).attrib['Name'] != 'MsiInstaller':
            continue
        result.append(dict(
            recordId=int(system.findtext('e:EventRecordID', namespaces=NAMESPACE)),
            code=int(system.findtext('e:EventID', namespaces=NAMESPACE)),
            data=[x.text.strip() for x in event.findall('e:EventData/e:Data', NAMESPACE) if x.text and x.text.strip()]))
    return result


def rollback_events(raw, after):
    events = [event for event in records(raw) if event['recordId'] > after]
    action = [event for event in events if event['code'] == 1013 and
              f'Product: {PRODUCT} -- {TRIAL_ERROR}' in ' '.join(event['data'])]
    finished = [event for event in events if event['code'] == 1033 and
                ' '.join(event['data']).startswith(f'{PRODUCT} 3.0.5 1033 1603 ')]
    if len(action) == len(finished) == 1 and action[0]['recordId'] < finished[0]['recordId']:
        return dict(previousRecordId=after, actionRecordId=action[0]['recordId'],
                    completedRecordId=finished[0]['recordId'])
    return None
