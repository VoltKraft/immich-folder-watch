"""Check the output of the shipping store and the two native RW-03 album examples."""
import json

from evidence import sha256


def observation(output, writer, reader, os_name, arch):
    result = json.loads((output / "result.json").read_bytes())
    if ((result["os"], result["arch"], result["writerSha256"], result["readerSha256"])
            != (os_name, arch, sha256(writer), sha256(reader))):
        raise ValueError("The album readback did not use the expected native programs")
    if [case["mode"] for case in result["cases"]] != ["sensitive", "insensitive"]:
        raise ValueError("The album readback must exercise both shipping case modes")
    for case in result["cases"]:
        mode = case["mode"]
        if (case["original"] != sha256(output / f"{mode}.db")
                or case["returnedSha256"] != sha256(output / f"{mode}-returned.db")
                or (case["rustBindings"], case["returnedBindings"]) != (3, 2)):
            raise ValueError(f"Inconsistent album rows or database bytes for {mode}")
    return result
