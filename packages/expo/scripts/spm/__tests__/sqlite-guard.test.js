'use strict';

const { warnSQLiteProperties, warnUnlinkedSQLiteVec } = require('../sqlite-guard');

const guard = (podfileProperties, autolinkedPackages = ['expo-sqlite']) =>
  warnSQLiteProperties({ podfileProperties, autolinkedPackages: new Set(autolinkedPackages) });

let warn;
beforeEach(() => {
  warn = jest.spyOn(console, 'warn').mockImplementation(() => {});
});
afterEach(() => warn.mockRestore());

describe('warnSQLiteProperties', () => {
  it('accepts an app that sets no expo-sqlite properties', () => {
    expect(() => guard({})).not.toThrow();
    expect(warn).not.toHaveBeenCalled();
  });

  it('ignores the properties when expo-sqlite is not autolinked', () => {
    const properties = {
      'expo.sqlite.useSQLCipher': 'true',
      'expo.sqlite.customBuildFlags': '-O2',
      'expo.sqlite.withSQLiteVecExtension': 'true',
    };
    expect(() => guard(properties, ['expo-crypto'])).not.toThrow();
    expect(warn).not.toHaveBeenCalled();
  });

  it.each([
    [{ 'expo.sqlite.useSQLCipher': 'true' }],
    [{ 'expo.sqlite.customBuildFlags': '-DSQLITE_MAX_LENGTH=1000 -USQLITE_ENABLE_FTS5' }],
    [{ 'expo.sqlite.enableFTS': 'false' }],
  ])('accepts %p, which the ExpoSQLiteConfig package carries, with no warning', (properties) => {
    expect(() => guard(properties)).not.toThrow();
    expect(warn).not.toHaveBeenCalled();
  });

  it('warns once for each custom build flag SwiftPM leaves out', () => {
    expect(() =>
      guard({ 'expo.sqlite.customBuildFlags': '-O2 -DSQLITE_MAX_LENGTH=1000 -Wall' })
    ).not.toThrow();
    expect(warn).toHaveBeenCalledTimes(2);
    const messages = warn.mock.calls.map(([message]) => message);
    expect(messages.every((message) => message.startsWith('[expo-spm-plugin] WARNING: '))).toBe(
      true
    );
    expect(messages[0]).toContain('`-O2`');
    expect(messages[1]).toContain('`-Wall`');
  });

  it('leaves the sqlite-vec warning to warnUnlinkedSQLiteVec', () => {
    expect(() => guard({ 'expo.sqlite.withSQLiteVecExtension': 'true' })).not.toThrow();
    expect(warn).not.toHaveBeenCalled();
  });
});

describe('warnUnlinkedSQLiteVec', () => {
  const VEC = { 'expo.sqlite.withSQLiteVecExtension': 'true' };
  const sqlite = (linkedAs, settingsPackages = []) => ({
    identity: { packageName: 'expo-sqlite' },
    linkedAs,
    settingsPackages,
  });
  const warnFor = (podfileProperties, linked, autolinkedPackages = ['expo-sqlite']) =>
    warnUnlinkedSQLiteVec(
      { podfileProperties, autolinkedPackages: new Set(autolinkedPackages) },
      linked
    );

  it('does not warn when expo-sqlite is built with ExpoSQLiteConfig, which links sqlite-vec', () => {
    warnFor(VEC, [sqlite('direct', ['ExpoSQLiteConfig'])]);
    expect(warn).not.toHaveBeenCalled();
  });

  it.each([
    ['links its precompiled artifact', [sqlite('precompiled')], 'precompiled'],
    [
      'builds it from a manifest that does not depend on ExpoSQLiteConfig',
      [sqlite('manifest')],
      'does not depend on ExpoSQLiteConfig',
    ],
    ['does not build it as an Expo module', [], 'not built from its own Package.swift'],
  ])('warns that sqlite-vec is not linked when the sync %s', (_, linked, why) => {
    warnFor(VEC, linked);
    expect(warn).toHaveBeenCalledTimes(1);
    const [message] = warn.mock.calls[0];
    expect(message).toMatch(/^\[expo-spm-plugin\] WARNING: /);
    expect(message).toContain('expo.sqlite.withSQLiteVecExtension');
    expect(message).toContain(why);
  });

  it.each([
    ['withSQLiteVecExtension is not "true"', {}, ['expo-sqlite']],
    ['expo-sqlite is not autolinked', VEC, ['expo-crypto']],
  ])('does not warn when %s', (_, podfileProperties, autolinked) => {
    warnFor(podfileProperties, [], autolinked);
    expect(warn).not.toHaveBeenCalled();
  });
});
