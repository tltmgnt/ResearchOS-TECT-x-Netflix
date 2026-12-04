"""Optional POSIX operator CLI for authenticated encrypted SQLite snapshots.

No live database encryption. Use private encrypted staging and separately stored keys.
"""
import argparse
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import stat
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from operations import copy_verified, verify

MAGIC=b"ROSBKP01"
MAX_PLAINTEXT=64*1024*1024
HEADER_SIZE=len(MAGIC)+16+12
MAX_ENVELOPE=HEADER_SIZE+MAX_PLAINTEXT+16

def private_dir(path):
    p=Path(path).resolve(strict=True)
    info=p.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError("Use an owner-only directory (0700) for staging and output")
    return p

def read_bounded(path,limit,private=False):
    # Refuse symlinks and special files; nonblocking open also avoids FIFO hangs.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Input must be a regular file")
        if private and (info.st_uid!=os.getuid() or info.st_mode&0o077):
            raise ValueError("Key file must be owner-only (0600)")
        if info.st_size>limit:
            raise ValueError("Input exceeds size limit")
        data=stream.read(limit+1)
        if len(data)>limit:
            raise ValueError("Input exceeds size limit")
        return data

def publish(destination,data):
    dest=Path(destination).absolute()
    parent=private_dir(dest.parent)
    dest=parent/dest.name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("Destination exists; refusing overwrite")
    fd,temp=tempfile.mkstemp(prefix=".protected-",dir=parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp,dest)
    finally:
        Path(temp).unlink(missing_ok=True)

def generate_key(destination):
    publish(destination,secrets.token_bytes(32))

def load_key(path):
    key=read_bounded(path,32,private=True)
    if len(key)!=32:
        raise ValueError("Expected exactly 32 random key bytes")
    return key

def key_id(key):
    return hashlib.sha256(key).digest()[:16]

def seal(plain,key):
    if len(key)!=32 or not 0<len(plain)<=MAX_PLAINTEXT:
        raise ValueError("Invalid key or snapshot size")
    nonce=secrets.token_bytes(12)
    header=MAGIC+key_id(key)+nonce
    return header+AESGCM(key).encrypt(nonce,plain,header)

def unseal(envelope,key):
    if len(key)!=32 or not HEADER_SIZE+16<len(envelope)<=MAX_ENVELOPE:
        raise ValueError("Invalid encrypted snapshot size")
    header=envelope[:HEADER_SIZE]
    if header[:len(MAGIC)]!=MAGIC or not hmac.compare_digest(header[len(MAGIC):len(MAGIC)+16],key_id(key)):
        raise ValueError("Encrypted snapshot authentication failed")
    try:
        return AESGCM(key).decrypt(header[-12:],envelope[HEADER_SIZE:],header)
    except InvalidTag:
        raise ValueError("Encrypted snapshot authentication failed") from None

def backup(source,destination,key_path,staging):
    key=load_key(key_path)
    private_dir(Path(destination).absolute().parent)
    with tempfile.TemporaryDirectory(prefix="snapshot-",dir=private_dir(staging)) as directory:
        snapshot=Path(directory)/"snapshot.db"
        counts=copy_verified(source,snapshot)
        envelope=seal(read_bounded(snapshot,MAX_PLAINTEXT,private=True),key)
        publish(destination,envelope)
    return counts

def verified_plain(source,key_path,staging,destination=None):
    key=load_key(key_path)
    if destination is not None:
        private_dir(Path(destination).absolute().parent)
    plain=unseal(read_bounded(source,MAX_ENVELOPE),key)
    with tempfile.TemporaryDirectory(prefix="restore-",dir=private_dir(staging)) as directory:
        snapshot=Path(directory)/"snapshot.db"
        publish(snapshot,plain)
        counts=verify(snapshot)
        if destination is not None:
            publish(destination,plain)
    return counts

def rotate(source,destination,old_key_path,new_key_path):
    old,new=load_key(old_key_path),load_key(new_key_path)
    if hmac.compare_digest(old,new):
        raise ValueError("Rotation requires a different key")
    plain=unseal(read_bounded(source,MAX_ENVELOPE),old)
    publish(destination,seal(plain,new))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    gen=sub.add_parser("keygen")
    gen.add_argument("destination")
    for action in ("backup","restore","verify","rotate"):
        p=sub.add_parser(action)
        p.add_argument("source")
        if action!="verify":
            p.add_argument("destination")
        p.add_argument("--key",required=True)
        if action=="rotate":
            p.add_argument("--new-key",required=True)
        else:
            p.add_argument("--staging-dir",required=True)
    args=parser.parse_args()
    try:
        if args.action=="keygen":
            generate_key(args.destination)
            result={"status":"key_created"}
        elif args.action=="rotate":
            rotate(args.source,args.destination,args.key,args.new_key)
            result={"status":"reencrypted"}
        else:
            counts=backup(args.source,args.destination,args.key,args.staging_dir) if args.action=="backup" else verified_plain(
                args.source,args.key,args.staging_dir,getattr(args,"destination",None))
            result={"status":"verified","counts":counts}
    except (ValueError,OSError,sqlite3.Error):
        parser.exit(1,"Protected backup operation failed; check key, permissions, size, snapshot integrity and destination.\n")
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":
    main()
