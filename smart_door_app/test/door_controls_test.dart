import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smart_door_app/models/user_model.dart';
import 'package:smart_door_app/providers/door_provider.dart';
import 'package:smart_door_app/widgets/door_status_card.dart';

void main() {
  for (final role in ['admin', 'member']) {
    testWidgets(
        'DoorStatusCard controls behave correctly for $role in locked and unlocked states',
        (tester) async {
      final user = UserModel(
        id: role == 'admin' ? 1 : 2,
        name: role == 'admin' ? 'Admin User' : 'Member User',
        username: role,
        role: role,
        isActive: true,
        isLoggedIn: true,
        createdAt: DateTime(2026, 1, 1),
        hasPin: false,
        hasTotp: false,
      );

      expect(user.canControl, isTrue);

      var lockCalls = 0;
      var unlockCalls = 0;

      // Locked state: Unlock enabled, Lock disabled, Request Access absent
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: DoorStatusCard(
              door: const DoorState(status: 'locked'),
              canControl: user.canControl,
              onLock: () => lockCalls++,
              onUnlock: () => unlockCalls++,
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 200));

      final lockedLockFinder = find.ancestor(
        of: find.text('Lock'),
        matching: find.bySubtype<OutlinedButton>(),
      );
      final lockedUnlockFinder = find.ancestor(
        of: find.text('Unlock'),
        matching: find.bySubtype<ElevatedButton>(),
      );

      expect(find.text('LOCKED'), findsOneWidget);
      expect(find.text('Request Access'), findsNothing);
      expect(tester.widget<OutlinedButton>(lockedLockFinder).onPressed, isNull);
      expect(tester.widget<ElevatedButton>(lockedUnlockFinder).onPressed,
          isNotNull);

      await tester.tap(lockedUnlockFinder);
      await tester.pump(const Duration(milliseconds: 100));
      expect(unlockCalls, 1);
      expect(lockCalls, 0);

      // Unlocked state: Lock enabled, Unlock disabled, Request Access absent
      lockCalls = 0;
      unlockCalls = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: DoorStatusCard(
              door: const DoorState(status: 'unlocked'),
              canControl: user.canControl,
              onLock: () => lockCalls++,
              onUnlock: () => unlockCalls++,
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 350));

      final unlockedLockFinder = find.ancestor(
        of: find.text('Lock'),
        matching: find.bySubtype<OutlinedButton>(),
      );
      final unlockedUnlockFinder = find.ancestor(
        of: find.text('Unlock'),
        matching: find.bySubtype<ElevatedButton>(),
      );

      expect(find.text('UNLOCKED'), findsOneWidget);
      expect(find.text('Request Access'), findsNothing);
      expect(tester.widget<OutlinedButton>(unlockedLockFinder).onPressed,
          isNotNull);
      expect(tester.widget<ElevatedButton>(unlockedUnlockFinder).onPressed,
          isNull);

      await tester.tap(unlockedLockFinder);
      await tester.pump(const Duration(milliseconds: 100));
      expect(lockCalls, 1);
      expect(unlockCalls, 0);
    });
  }

  testWidgets(
      'DoorStatusCard loading state shows spinner and no action buttons',
      (tester) async {
    final user = UserModel(
      id: 1,
      name: 'Admin User',
      username: 'admin',
      role: 'admin',
      isActive: true,
      isLoggedIn: true,
      createdAt: DateTime(2026, 1, 1),
      hasPin: false,
      hasTotp: false,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: DoorStatusCard(
            door: const DoorState(status: 'locked', isLoading: true),
            canControl: user.canControl,
            onLock: () {},
            onUnlock: () {},
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    expect(find.text('Lock'), findsNothing);
    expect(find.text('Unlock'), findsNothing);
    expect(find.text('Request Access'), findsNothing);
    expect(find.bySubtype<ButtonStyleButton>(), findsNothing);
  });
}
