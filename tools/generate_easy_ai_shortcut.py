"""The Siri shortcut of Easy AI: "TV", which asks what you want, sends it to the assistant of the TV and has Siri read
the answer. One file for each language of Easy AI, in script.easy.ai/resources/shortcuts.

The shortcut holds no address and no key. The address of the TV, with its key, as http://192.168.1.20:8765/ask/<key>,
is the one question the Shortcuts app asks when it is added; the page of Siri of Easy AI copies it.

The Shortcuts app adds only signed files, which only a Mac signs, with the Apple account it is signed in to. Signed
for anyone, a file adds on any iPhone, of any account, and holds no name or address of who signed it. The
certificate of the signature lasts about two years, so the files are signed again before it ends:

    python3 tools/generate_easy_ai_shortcut.py           # writes and signs the files, on a Mac
    python3 tools/generate_easy_ai_shortcut.py --unsigned # writes the files only, as <name>.unsigned.shortcut
"""

import os
import plistlib
import subprocess
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "..", "script.easy.ai", "resources", "shortcuts")
# The replacement character marks where a variable goes in a text of the Shortcuts app.
MARK = "\ufffc"
# Signing takes a few seconds, as the Mac asks Apple for the signature through iCloud.
SIGN_TIMEOUT = 120

TEXTS = {
    "en": {"ask": "What do you want on the TV?",
           "question": "Paste the address of the TV, which the Siri page of Easy AI copied"},
    "pt": {"ask": "O que você quer na TV?",
           "question": "Cole o endereço da TV, que a página da Siri da Easy AI copiou"},
}


def variable(output_uuid, name):
    """A text made of the result of an earlier action."""
    return {"Value": {"string": MARK, "attachmentsByRange": {"{0, 1}": {
        "OutputUUID": output_uuid, "Type": "ActionOutput", "OutputName": name}}},
        "WFSerializationType": "WFTextTokenString"}


def plain(text):
    return {"Value": {"string": text, "attachmentsByRange": {}}, "WFSerializationType": "WFTextTokenString"}


def shortcut(language):
    texts = TEXTS[language]
    asked, answered = str(uuid.uuid4()).upper(), str(uuid.uuid4()).upper()
    actions = [
        # Through Siri, Siri says the question and listens.
        {"WFWorkflowActionIdentifier": "is.workflow.actions.ask",
         "WFWorkflowActionParameters": {"UUID": asked, "WFInputType": "Text", "WFAskActionPrompt": texts["ask"]}},
        # /ask takes the question as a form, text=..., and answers in plain text, made to be read aloud.
        {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
         "WFWorkflowActionParameters": {
             "UUID": answered, "WFURL": "", "WFHTTPMethod": "POST", "WFHTTPBodyType": "Form", "ShowHeaders": False,
             "WFFormValues": {"Value": {"WFDictionaryFieldValueItems": [
                 {"WFItemType": 0, "WFKey": plain("text"), "WFValue": variable(asked, "Provided Input")}]},
                 "WFSerializationType": "WFDictionaryFieldValue"}}},
        # Through Siri, Siri reads the result.
        {"WFWorkflowActionIdentifier": "is.workflow.actions.showresult",
         "WFWorkflowActionParameters": {"Text": variable(answered, "Contents of URL")}},
    ]
    return {
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowClientVersion": "2302.0.4",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983},
        "WFWorkflowImportQuestions": [{"ActionIndex": 1, "Category": "Parameter", "DefaultValue": "",
                                       "ParameterKey": "WFURL", "Text": texts["question"]}],
        "WFWorkflowTypes": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowOutputContentItemClasses": [],
        "WFQuickActionSurfaces": [],
        "WFWorkflowHasOutputFallback": False,
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowActions": actions,
    }


def main():
    unsigned_only = "--unsigned" in sys.argv[1:]
    os.makedirs(FOLDER, exist_ok=True)
    for language in TEXTS:
        # The name of the file is the name of the shortcut, and so what is said to Siri.
        target = os.path.join(FOLDER, language, "TV.shortcut")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        unsigned = target.replace(".shortcut", ".unsigned.shortcut")
        with open(unsigned, "wb") as output:
            plistlib.dump(shortcut(language), output, fmt=plistlib.FMT_BINARY)
        if unsigned_only:
            print("wrote", unsigned)
            continue
        try:
            subprocess.run(["shortcuts", "sign", "--mode", "anyone", "--input", unsigned, "--output", target],
                           check=True, timeout=SIGN_TIMEOUT)
        except subprocess.TimeoutExpired:
            sys.exit("shortcuts sign did not answer in %d seconds. It waits on cloudd, the iCloud service of the Mac, "
                     "which can stop answering after weeks without a restart: run killall cloudd (macOS starts it "
                     "again by itself) and try again." % SIGN_TIMEOUT)
        os.chmod(target, 0o644)
        os.remove(unsigned)
        print("signed", target)


if __name__ == "__main__":
    main()
