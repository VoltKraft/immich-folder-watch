import copy
import unittest

from album_selection_peer import EXPECTED_READS, verify_guest


def example():
    asset = '9123b245-4b6c-4c54-a696-5d5ef378b150'
    digest, filename = 'a'*64, 'shared-photo.png'
    titles = ('Original album', 'Second album')
    times = [f'2026-12-10T12:00:00.000000{i}Z' for i in range(1,4)]
    inputs = dict(packageSha256='b'*64, files={'sample.png':digest})
    folder = 'C:\\private\\Album mirror'
    original = dict(rowid=1, asset_id=asset, source_path=folder, relative_path=filename, direction=1,
                    status=0, last_synchronized_at_utc=times[0], file_size=20)
    checks = {}
    for phase, count in EXPECTED_READS.items():
        title = titles[int(phase != 'initial')]
        checks[phase] = dict(row=dict(original, album_name=title), clock=times[0], revision=f'config-{title}',
                             source=dict(path=folder, mode='sync', albumName=title),
                             file=dict(bytes=20, sha256=digest, fileId='42', mtimeNs='100', device=7),
                             originalReads=count, host=dict(verified=phase, originalReads=count))
    # All three workers may reuse one Windows PID in different process generations.
    sessions = [dict(editorPid=7,editorStart=times[0],exit=0,workers=dict(initial=20,applied=20),
                     workerStarts=dict(initial=times[0],applied=times[1])),
                dict(editorPid=7,editorStart=times[2],exit=0,workers=dict(restart=20),workerStarts=dict(restart=times[2]))]
    request = dict(method='GET',path='/api/assets/'+asset+'/original',status=200,originalSha256=digest,bytes=20)
    result = dict(packageSha256=inputs['packageSha256'], filesystem='NTFS', uploads=[], successfulMutations=[],
                  fixture=dict(sha256=digest, filename=filename, assetId=asset, albums=dict(zip(titles,('a','b')))),
                  checks=checks, sessions=sessions, requests=[request,dict(request)])
    return inputs, result


class AlbumSelectionTests(unittest.TestCase):
    def test_recycled_pids_still_identify_distinct_processes(self):
        inputs, result = example()
        verify_guest(inputs, result)
        first = result['sessions'][0]
        first['workerStarts']['applied'] = first['workerStarts']['initial']
        with self.assertRaises(AssertionError):
            verify_guest(inputs, result)

    def test_changed_object_or_extra_failed_original_is_rejected(self):
        inputs, result = example()
        replacement = copy.deepcopy(result)
        replacement['checks']['restart']['file']['fileId'] = '43'
        with self.assertRaises(ValueError):
            verify_guest(inputs, replacement)
        result['requests'].append(dict(method='GET',path=result['requests'][0]['path'],status=503))
        with self.assertRaises(ValueError):
            verify_guest(inputs, result)


if __name__ == '__main__':
    unittest.main()
