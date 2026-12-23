// SPDX-License-Identifier: Apache-2.0
// Cross-repository private review fixture; copied into the pinned App test checkout.
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ocf_preview/official_locale_snapshot_store.dart';

const tags = ['en-US', 'es', 'pt-BR'];

void main() {
  test('actual Core producer bytes fit the pinned App parser and store', () async {
    final source = Directory(Platform.environment['OCF_CONTRACT_DIR']!);
    final envelope = jsonDecode(
      File('${source.path}/review.json').readAsStringSync(),
    ) as Map<String, dynamic>;
    expect(envelope['productionAuthorized'], isFalse);
    expect(envelope['audioInventoryVerified'], isFalse);
    final candidates = envelope['candidatePacks'] as Map<String, dynamic>;
    final evidence =
        envelope['sourceReviewEvidence']['functions'] as Map<String, dynamic>;
    final root = await Directory.systemTemp.createTemp('ocf-core-contract.');
    addTearDown(() => root.delete(recursive: true));
    final input = <String, ({String sha256, Uint8List bytes})>{};
    for (final tag in tags) {
      final raw = File('${source.path}/$tag.json').readAsBytesSync();
      final receipt = candidates[tag] as Map<String, dynamic>;
      expect(raw.length, receipt['bytes']);
      expect(sha256.convert(raw).toString(), receipt['sha256']);
      input[tag] = (sha256: receipt['sha256'] as String, bytes: raw);
    }
    final baseline = LocaleSnapshotInput(
      sequence: envelope['sequence'] as int,
      coreRevision: envelope['coreRevision'] as String,
      audioRevision: envelope['proposedAudioRevision'] as String,
      packs: input,
    );
    OfficialLocaleSnapshotStore open() => OfficialLocaleSnapshotStore(
      root: root,
      bundled: baseline,
      supportedReader: 1,
      verifiedAudio: (_, _, _) => false,
    );
    final initial = await open().read();
    for (final tag in tags) {
      final functions = initial.forLocale(tag).functions;
      final rows = evidence[tag] as List<dynamic>;
      expect(functions.keys, rows.map((row) => row['functionId']));
      for (final row in rows) {
        final function = functions[row['functionId']]!;
        expect(function.audio, isEmpty);
        final guideTitle = row['guide']['title'];
        final provenance = tag == 'en-US'
            ? row['source']
            : row['source']['function'];
        expect(provenance['file'], startsWith('${function.id}-'));
        expect(provenance['sha256'], matches(RegExp(r'^[a-f0-9]{64}
        expect(
          function.transcript.map((event) => event.text),
          (row['orderedEvents'] as List<dynamic>).map((event) => event['text']),
        );
        for (final command in function.commands) {
          expect(initial.cue(tag, function.id, command.id)!.command, command);
        }
      }
    }
    LocaleSnapshotInput next(int sequence, {bool rewriteEnglish = false}) {
      final changed = <String, ({String sha256, Uint8List bytes})>{};
      for (final tag in tags) {
        final data = jsonDecode(utf8.decode(input[tag]!.bytes));
        data['sequence'] = sequence;
        if (rewriteEnglish && tag == 'en-US') {
          data['functions'][0]['title'] = 'Unexpected English rewrite';
        }
        final raw = Uint8List.fromList(utf8.encode(jsonEncode(data)));
        changed[tag] = (sha256: sha256.convert(raw).toString(), bytes: raw);
      }
      return LocaleSnapshotInput(
        sequence: sequence,
        coreRevision: baseline.coreRevision,
        audioRevision: baseline.audioRevision,
        packs: changed,
      );
    }
    final updated = await open().admit(next(2));
    expect(updated.sequence, 2);
    await expectLater(
      open().admit(next(3, rewriteEnglish: true)),
      throwsFormatException,
    );
    final cold = await open().read();
    expect(cold.sequence, 2);
    for (final tag in tags) {
      final actual = cold.forLocale(tag).functions;
      final original = initial.forLocale(tag).functions;
      expect(actual.keys, original.keys);
      for (final id in original.keys) {
        expect(actual[id]!.title, original[id]!.title);
        expect(actual[id]!.commands, original[id]!.commands);
        expect(actual[id]!.transcript, original[id]!.transcript);
        expect(actual[id]!.audio, isEmpty);
      }
    }
  });
}
)));
        if (tag == 'en-US') {
          // Canonical guide values carry their independent review status.
          expect(guideTitle, isA<Map<String, dynamic>>());
          expect(guideTitle['status'], isIn(['canonical', 'reviewed']));
          expect(function.title, guideTitle['text']);
        } else {
          // The provisional function preview returns only the localized text
          // here; its exact source receipt above is still required.
          expect(guideTitle, isA<String>());
          expect(function.title, guideTitle);
        }
        expect(
          function.transcript.map((event) => event.text),
          (row['orderedEvents'] as List<dynamic>).map((event) => event['text']),
        );
        for (final command in function.commands) {
          expect(initial.cue(tag, function.id, command.id)!.command, command);
        }
      }
    }
    LocaleSnapshotInput next(int sequence, {bool rewriteEnglish = false}) {
      final changed = <String, ({String sha256, Uint8List bytes})>{};
      for (final tag in tags) {
        final data = jsonDecode(utf8.decode(input[tag]!.bytes));
        data['sequence'] = sequence;
        if (rewriteEnglish && tag == 'en-US') {
          data['functions'][0]['title'] = 'Unexpected English rewrite';
        }
        final raw = Uint8List.fromList(utf8.encode(jsonEncode(data)));
        changed[tag] = (sha256: sha256.convert(raw).toString(), bytes: raw);
      }
      return LocaleSnapshotInput(
        sequence: sequence,
        coreRevision: baseline.coreRevision,
        audioRevision: baseline.audioRevision,
        packs: changed,
      );
    }
    final updated = await open().admit(next(2));
    expect(updated.sequence, 2);
    await expectLater(
      open().admit(next(3, rewriteEnglish: true)),
      throwsFormatException,
    );
    final cold = await open().read();
    expect(cold.sequence, 2);
    for (final tag in tags) {
      expect(cold.forLocale(tag).functions.keys, initial.forLocale(tag).functions.keys);
    }
  });
}
