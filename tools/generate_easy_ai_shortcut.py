"""The Siri shortcut of Easy AI: "TV", which asks what you want, sends it to the assistant of the TV and has Siri read
the answer, then asks for more and listens again, so a conversation goes on without "Hey Siri" before each question,
until you say no, stop or thanks. One file for each language of Easy AI, in script.easy.ai/resources/shortcuts.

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
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "..", "script.easy.ai", "resources", "shortcuts")
# The replacement character marks where a variable goes in a text of the Shortcuts app.
MARK = "\ufffc"
# Signing takes a few seconds, as the Mac asks Apple for the signature through iCloud.
SIGN_TIMEOUT = 120
SIGN_ATTEMPTS, SIGN_PAUSE = 4, 8

TEXTS = {
    "en": {"ask": "What do you want on the TV?", "more": "Anything else?",
           "question": "Paste the address of the TV, which the Siri page of Easy AI copied"},
    "pt": {"ask": "O que você quer na TV?", "more": "Mais alguma coisa?",
           "question": "Cole o endereço da TV, que a página da Siri da Easy AI copiou"},
}
# After each answer Siri asks for more and listens again, up to this many questions, until one of these words, in
# either language, alone, ends the conversation.
ROUNDS = 30
ENOUGH = (r"^\W*(n[aã]o|no|nope|pare|parar|para|chega|stop|obrigad[oa]|valeu|tchau|nada|s[oó] isso|pronto|"
          r"cancelar|thanks|thank you|bye|nothing|that'?s all|done|cancel)\W*$")
# The name of the variable that holds the question being sent.
QUESTION = "question"


def output(output_uuid, name):
    """The result of an earlier action, as a text."""
    return {"Value": {"string": MARK, "attachmentsByRange": {"{0, 1}": {
        "OutputUUID": output_uuid, "Type": "ActionOutput", "OutputName": name}}},
        "WFSerializationType": "WFTextTokenString"}


def named(name):
    """A named variable, as a text."""
    return {"Value": {"string": MARK, "attachmentsByRange": {"{0, 1}": {"Type": "Variable", "VariableName": name}}},
            "WFSerializationType": "WFTextTokenString"}


def attachment(output_uuid, name):
    """The result of an earlier action, as the input of an action."""
    return {"Value": {"OutputUUID": output_uuid, "Type": "ActionOutput", "OutputName": name},
            "WFSerializationType": "WFTextTokenAttachment"}


def plain(text):
    return {"Value": {"string": text, "attachmentsByRange": {}}, "WFSerializationType": "WFTextTokenString"}


def action(identifier, **parameters):
    return {"WFWorkflowActionIdentifier": "is.workflow.actions." + identifier, "WFWorkflowActionParameters": parameters}


def new_id():
    return str(uuid.uuid4()).upper()


def ask(prompt):
    """Through Siri, Siri says the prompt and listens; what was said becomes the question."""
    asked = new_id()
    return [action("ask", UUID=asked, WFInputType="Text", WFAskActionPrompt=prompt),
            action("setvariable", WFVariableName=QUESTION, WFInput=attachment(asked, "Provided Input"))]


def shortcut(language):
    texts = TEXTS[language]
    loop, enough, matched, answered = new_id(), new_id(), new_id(), new_id()
    actions = ask(texts["ask"]) + [
        action("repeat.count", GroupingIdentifier=loop, WFControlFlowMode=0, WFRepeatCount=ROUNDS),
        # A no, a thanks or a stop ends it.
        action("text.match", UUID=matched, WFMatchTextPattern=ENOUGH, WFMatchTextCaseSensitive=False,
               text=named(QUESTION)),
        action("conditional", GroupingIdentifier=enough, WFControlFlowMode=0, WFCondition=100,
               WFInput={"Type": "Variable", "Variable": attachment(matched, "Matches")}),
        action("exit"),
        action("conditional", GroupingIdentifier=enough, WFControlFlowMode=2),
        # /ask takes the question as a form, text=..., and answers in plain text, made to be read aloud.
        action("downloadurl", UUID=answered, WFURL="", WFHTTPMethod="POST", WFHTTPBodyType="Form", ShowHeaders=False,
               WFFormValues={"Value": {"WFDictionaryFieldValueItems": [
                   {"WFItemType": 0, "WFKey": plain("text"), "WFValue": named(QUESTION)}]},
                   "WFSerializationType": "WFDictionaryFieldValue"}),
        # Through Siri, Siri reads the result, then asks for more.
        action("showresult", Text=output(answered, "Contents of URL")),
    ] + ask(texts["more"]) + [
        action("repeat.count", GroupingIdentifier=loop, WFControlFlowMode=2),
    ]
    address = next(index for index, item in enumerate(actions)
                   if item["WFWorkflowActionIdentifier"].endswith(".downloadurl"))
    return {
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowClientVersion": "2302.0.4",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983},
        "WFWorkflowImportQuestions": [{"ActionIndex": address, "Category": "Parameter", "DefaultValue": "",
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
            # A signature right after another one at times fails with "The file doesn't exist", and works a few
            # seconds later.
            for attempt in range(SIGN_ATTEMPTS):
                try:
                    subprocess.run(["shortcuts", "sign", "--mode", "anyone", "--input", unsigned, "--output", target],
                                   check=True, timeout=SIGN_TIMEOUT)
                    break
                except subprocess.CalledProcessError:
                    if attempt == SIGN_ATTEMPTS - 1:
                        raise
                    time.sleep(SIGN_PAUSE)
        except subprocess.TimeoutExpired:
            sys.exit("shortcuts sign did not answer in %d seconds. It waits on cloudd, the iCloud service of the Mac, "
                     "which can stop answering after weeks without a restart: run killall cloudd (macOS starts it "
                     "again by itself) and try again." % SIGN_TIMEOUT)
        os.chmod(target, 0o644)
        os.remove(unsigned)
        print("signed", target)


if __name__ == "__main__":
    main()
