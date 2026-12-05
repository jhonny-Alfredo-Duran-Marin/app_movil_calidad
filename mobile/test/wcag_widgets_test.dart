import 'dart:convert';

import 'package:comunicacion_lsb/core/config/api_config.dart';
import 'package:comunicacion_lsb/core/theme/wcag_theme.dart';
import 'package:comunicacion_lsb/models/conversacion_resumen.dart';
import 'package:comunicacion_lsb/models/mensaje.dart';
import 'package:comunicacion_lsb/models/usuario_sesion.dart';
import 'package:comunicacion_lsb/screens/acceso_correo_screen.dart';
import 'package:comunicacion_lsb/screens/conversacion_screen.dart';
import 'package:comunicacion_lsb/screens/lista_chats_screen.dart';
import 'package:comunicacion_lsb/services/api_service.dart';
import 'package:comunicacion_lsb/widgets/grabar_senas_button_widget.dart';
import 'package:comunicacion_lsb/widgets/mensaje_burbuja_widget.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  group('Pruebas WCAG 2.2, Chat 1 a 1 y ApiService (flutter_test)', () {
    test('1. Contraste WCAG 2.2 >= 4.5:1 en paleta principal', () {
      expect(
        WcagTheme.calcularRelacionContraste(Colors.white, WcagTheme.primario),
        greaterThanOrEqualTo(4.5),
      );
      expect(
        WcagTheme.calcularRelacionContraste(
          Colors.white,
          WcagTheme.secundarioCamara,
        ),
        greaterThanOrEqualTo(4.5),
      );
      expect(
        WcagTheme.calcularRelacionContraste(
          Colors.white,
          WcagTheme.errorAltoContraste,
        ),
        greaterThanOrEqualTo(4.5),
      );
      expect(
        WcagTheme.calcularRelacionContraste(
          WcagTheme.textoOscuro,
          WcagTheme.fondoClaro,
        ),
        greaterThanOrEqualTo(4.5),
      );
    });

    testWidgets(
      '2. GrabarSenasButtonWidget cumple tamaño táctil >= 48dp y Semantics',
      (tester) async {
        var presionado = false;
        await tester.pumpWidget(
          MaterialApp(
            theme: WcagTheme.buildTheme(),
            home: Scaffold(
              body: Padding(
                padding: const EdgeInsets.all(16),
                child: GrabarSenasButtonWidget(
                  onPressed: () {
                    presionado = true;
                  },
                ),
              ),
            ),
          ),
        );

        final botonFinder = find.byType(ElevatedButton);
        expect(botonFinder, findsOneWidget);
        final size = tester.getSize(botonFinder);
        expect(size.height, greaterThanOrEqualTo(WcagTheme.minTouchTarget));
        expect(size.width, greaterThanOrEqualTo(WcagTheme.minTouchTarget));
        expect(
          find.bySemanticsLabel(
            'Grabar señas en Lengua de Señas Boliviana para traducir a texto',
          ),
          findsOneWidget,
        );

        await tester.tap(botonFinder);
        expect(presionado, isTrue);
      },
    );

    testWidgets(
      '3. AccesoCorreoScreen valida nombre y correo y navega a ListaChatsScreen',
      (tester) async {
        var llamadasApi = 0;
        final mockClient = MockClient((request) async {
          llamadasApi += 1;
          if (request.url.path == '/api/v1/usuarios/acceso') {
            return http.Response(
              jsonEncode({
                'usuario_id': 1,
                'correo': 'ana@uagrm.edu.bo',
                'nombre': 'Ana',
                'nuevo_usuario': true,
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/conversaciones/usuario/1') {
            return http.Response(jsonEncode([]), 200);
          }
          if (request.url.path == '/api/v1/usuarios/buscar') {
            return http.Response(jsonEncode([]), 200);
          }
          return http.Response('Not found', 404);
        });

        final api = ApiService(baseUrl: 'http://localhost:8000', client: mockClient);

        await tester.pumpWidget(
          MaterialApp(
            theme: WcagTheme.buildTheme(),
            home: AccesoCorreoScreen(apiService: api),
          ),
        );

        await tester.tap(find.text('Continuar'));
        await tester.pump();
        expect(find.text('Ingrese su nombre'), findsOneWidget);
        expect(find.text('Ingrese un correo electrónico válido'), findsOneWidget);
        expect(llamadasApi, 0);

        await tester.enterText(find.byKey(const Key('campo_nombre')), 'Ana');
        await tester.enterText(
          find.byKey(const Key('campo_correo')),
          'ana@uagrm.edu.bo',
        );
        await tester.tap(find.text('Continuar'));
        await tester.pumpAndSettle();

        expect(find.text('Chats LSB'), findsOneWidget);
        expect(find.text('Hola, Ana'), findsOneWidget);
        expect(llamadasApi, greaterThanOrEqualTo(2));
      },
    );

    testWidgets(
      '4. ListaChatsScreen busca contactos por correo y abre el chat 1 a 1',
      (tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/conversaciones/usuario/1') {
            return http.Response(jsonEncode([]), 200);
          }
          if (request.url.path == '/api/v1/usuarios/buscar') {
            final q = request.url.queryParameters['correo'] ?? '';
            if (q.isEmpty) {
              return http.Response(jsonEncode([]), 200);
            }
            return http.Response(
              jsonEncode([
                {
                  'usuario_id': 2,
                  'correo': 'juan@uagrm.edu.bo',
                  'nombre': 'Juan',
                }
              ]),
              200,
            );
          }
          if (request.url.path == '/api/v1/conversaciones' &&
              request.method == 'POST') {
            return http.Response(
              jsonEncode({
                'conversacion_id': 10,
                'contacto_id': 2,
                'contacto_nombre': 'Juan',
                'contacto_correo': 'juan@uagrm.edu.bo',
                'ultimo_mensaje': null,
                'fecha_ultimo_mensaje': null,
                'estado': 'ACTIVA',
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/mensajes/10') {
            return http.Response(jsonEncode([]), 200);
          }
          return http.Response('Not found', 404);
        });

        final api = ApiService(baseUrl: 'http://localhost:8000', client: mockClient);
        const sesion = UsuarioSesion(
          usuarioId: 1,
          correo: 'ana@uagrm.edu.bo',
          nombre: 'Ana',
          nuevoUsuario: false,
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: WcagTheme.buildTheme(),
            home: ListaChatsScreen(
              sesion: sesion,
              apiService: api,
              enablePolling: false,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.enterText(
          find.byKey(const Key('campo_buscar_correo')),
          'juan',
        );
        await tester.tap(find.text('Buscar'));
        await tester.pumpAndSettle();

        expect(find.text('Juan'), findsOneWidget);
        expect(find.text('Chatear'), findsOneWidget);

        await tester.tap(find.text('Chatear'));
        await tester.pumpAndSettle();

        expect(find.text('Inicia tu chat con Juan'), findsOneWidget);
      },
    );

    testWidgets(
      '5. ConversacionScreen envía mensaje de texto y respeta RN04 (120 chars)',
      (tester) async {
        final mensajesMock = <Map<String, dynamic>>[];
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/mensajes/10' &&
              request.method == 'GET') {
            return http.Response(jsonEncode(mensajesMock), 200);
          }
          if (request.url.path == '/api/v1/mensajes/texto' &&
              request.method == 'POST') {
            final body = jsonDecode(request.body) as Map<String, dynamic>;
            final nuevo = {
              'id': 1,
              'conversacion_id': 10,
              'remitente_id': 1,
              'remitente_nombre': 'Ana',
              'tipo_origen': 'TEXTO_A_VIDEO',
              'contenido_texto': body['texto'],
              'url_video': '/static/videos_generados/demo.mp4',
              'glosas': ['HOLA', 'J', 'U', 'A', 'N'],
              'confianza_ia': null,
              'fecha_hora': '2026-11-28 10:00:00',
            };
            mensajesMock.add(nuevo);
            return http.Response(jsonEncode(nuevo), 200);
          }
          return http.Response('Not found', 404);
        });

        final api = ApiService(baseUrl: 'http://localhost:8000', client: mockClient);
        const sesion = UsuarioSesion(
          usuarioId: 1,
          correo: 'ana@uagrm.edu.bo',
          nombre: 'Ana',
          nuevoUsuario: false,
        );
        const conv = ConversacionResumen(
          conversacionId: 10,
          contactoId: 2,
          contactoNombre: 'Juan',
          contactoCorreo: 'juan@uagrm.edu.bo',
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: WcagTheme.buildTheme(),
            home: ConversacionScreen(
              sesion: sesion,
              conversacion: conv,
              apiService: api,
              enableWebSocket: false,
            ),
          ),
        );
        await tester.pumpAndSettle();

        final botonEnviarFinder = find.widgetWithText(ElevatedButton, 'Enviar');
        expect(
          tester.widget<ElevatedButton>(botonEnviarFinder).onPressed,
          isNull,
        );

        final textField = tester.widget<TextField>(find.byType(TextField));
        expect(textField.maxLength, 120);

        await tester.enterText(find.byType(TextField), 'Hola Juan');
        await tester.pump();
        expect(
          tester.widget<ElevatedButton>(botonEnviarFinder).onPressed,
          isNotNull,
        );

        await tester.tap(botonEnviarFinder);
        await tester.pumpAndSettle();

        expect(find.text('Hola Juan'), findsOneWidget);
        expect(find.text('Tú'), findsOneWidget);
        expect(find.text('Ver Video LSB'), findsOneWidget);
      },
    );

    testWidgets(
      '6. MensajeBurbujaWidget diferencia mensaje recibido con video de señas',
      (tester) async {
        var videoAbierto = false;
        const msgVideo = Mensaje(
          id: 2,
          conversacionId: 10,
          remitenteId: 2,
          remitenteNombre: 'Juan',
          tipoOrigen: 'VIDEO_SENA',
          contenidoTexto: 'Video en lengua de señas',
          urlVideo: '/static/videos_generados/sena_1.mp4',
          fechaHora: '2026-11-28 10:01:00',
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: WcagTheme.buildTheme(),
            home: Scaffold(
              body: MensajeBurbujaWidget(
                mensaje: msgVideo,
                esMio: false,
                onVerVideo: () {
                  videoAbierto = true;
                },
              ),
            ),
          ),
        );

        expect(find.text('Juan'), findsOneWidget);
        expect(find.text('Video en lengua de señas'), findsOneWidget);

        final verVideoBtn = find.widgetWithText(
          ElevatedButton,
          'Ver Video (Seña)',
        );
        expect(
          tester.getSize(verVideoBtn).height,
          greaterThanOrEqualTo(WcagTheme.minTouchTarget),
        );

        await tester.tap(verVideoBtn);
        expect(videoAbierto, isTrue);
      },
    );

    test('7. ApiService maneja errores HTTP 422 y respuestas de mensajería', () async {
      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/conversaciones') {
          return http.Response(
            jsonEncode({'detail': 'No puedes iniciar una conversación contigo mismo.'}),
            422,
          );
        }
        if (request.url.path == '/api/v1/mensajes/texto') {
          return http.Response(
            jsonEncode({
              'id': 3,
              'conversacion_id': 10,
              'remitente_id': 1,
              'remitente_nombre': 'Ana',
              'tipo_origen': 'TEXTO',
              'contenido_texto': 'Hola',
              'url_video': null,
              'confianza_ia': null,
              'fecha_hora': '2026-11-28 10:02:00',
            }),
            200,
          );
        }
        return http.Response('[]', 200);
      });

      final api = ApiService(baseUrl: 'http://localhost:8000', client: mockClient);

      await expectLater(
        api.crearOAbrirConversacion(
          usuarioId: 1,
          correoContacto: 'ana@uagrm.edu.bo',
        ),
        throwsA(
          isA<ApiException>()
              .having((e) => e.statusCode, 'statusCode', 422)
              .having((e) => e.message, 'message', contains('contigo mismo')),
        ),
      );

      final enviado = await api.enviarMensajeTexto(
        conversacionId: 10,
        remitenteId: 1,
        texto: 'Hola',
      );
      expect(enviado.remitenteNombre, 'Ana');
      expect(enviado.contenidoTexto, 'Hola');
      expect(
        ApiConfig.resolveWebSocketUrl(
          '/ws/chat/1/2',
          overrideBaseUrl: 'http://192.168.1.5:8000',
        ),
        'ws://192.168.1.5:8000/ws/chat/1/2',
      );
    });
  });
}
