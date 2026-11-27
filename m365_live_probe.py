#!/usr/bin/env python3
"""Opt-in, READ-ONLY Microsoft Graph live connectivity probe.

It does not alter SharePoint, Excel, local TaskAFDY records, or token metadata
(except approved OAuth refresh-token rotation performed by the auth provider).
The output deliberately omits remote data, credentials and tenant identifiers.
This is NOT a full two-way synchronization acceptance test.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import quote

import m365_auth
import m365_connector

_ID = re.compile(r"[A-Za-z0-9_.!{}:-]{1,220}\Z")


def _check_identifier(value):
    if not _ID.fullmatch(value):
        raise ValueError("Invalid Microsoft Graph identifier")
    return quote(value, safe="")


def check_connection(site_id=None, list_id=None, drive_id=None, item_id=None,
                     table_name=None, graph_call=None):
    graph_call = graph_call or m365_connector.graph_call
    results = {"mode":m365_auth.auth_mode(), "auth_configured":m365_auth.configured(),
               "scope":"Read-only remote connectivity only; mutations, conflict recovery and "
                       "token expiry must be tested separately.",
               "sharepoint_list":"not_requested","excel_table":"not_requested",
               "f05_live_sync_accepted":False,"f06_live_renewal_accepted":False}
    if bool(site_id) != bool(list_id):
        raise ValueError("Provide both site and list identifiers")
    if any((drive_id,item_id,table_name)) and not all((drive_id,item_id,table_name)):
        raise ValueError("Provide drive, workbook item and table identifiers together")
    if not ((site_id and list_id) or (drive_id and item_id and table_name)):
        raise ValueError("Provide a SharePoint List and/or Excel table for read-only testing")
    if site_id and list_id:
        try:
            path = ("/sites/"+_check_identifier(site_id)+"/lists/"
                    +_check_identifier(list_id)+"/items?$top=1")
            result = graph_call("GET",path)
            if not isinstance(result,dict) or not isinstance(result.get("value"),list):
                raise ValueError("Invalid Graph response shape")
            results["sharepoint_list"]="reachable_read_only"
        except (ValueError, OSError, TypeError):
            results["sharepoint_list"]="failed"
    if drive_id and item_id and table_name:
        try:
            path=("/drives/"+_check_identifier(drive_id)+"/items/"
                  +_check_identifier(item_id)+"/workbook/tables/"
                  +_check_identifier(table_name)+"/columns")
            result=graph_call("GET",path)
            if not isinstance(result,dict) or not isinstance(result.get("value"),list):
                raise ValueError("Invalid Graph response shape")
            results["excel_table"]="reachable_read_only"
        except (ValueError, OSError, TypeError):
            results["excel_table"]="failed"
    return results


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("site-id","list-id","drive-id","item-id","table-name"):
        parser.add_argument("--"+arg)
    parser.add_argument("--report", type=Path)
    args=parser.parse_args(argv)
    try:
        result=check_connection(args.site_id,args.list_id,args.drive_id,args.item_id,args.table_name)
    except ValueError as exc:
        result={"error":str(exc),"f05_live_sync_accepted":False,
                "f06_live_renewal_accepted":False}
    output=json.dumps(result,indent=2,sort_keys=True)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(output+"\n")
    return 0 if result.get("sharepoint_list")!="failed" and result.get("excel_table")!="failed" and "error" not in result else 2

if __name__=="__main__":
    raise SystemExit(main())
