import 'dart:convert';

import 'package:http/http.dart' as http;

/// Error returned by the Odoo REST API (`{"error": {"code", "message"}}`).
class OdooApiException implements Exception {
  OdooApiException(this.statusCode, this.code, this.message);

  final int statusCode;
  final String code;
  final String message;

  @override
  String toString() => 'OdooApiException($statusCode, $code): $message';
}

/// A page of results with pagination metadata.
class Page<T> {
  Page({required this.items, required this.total, required this.limit, required this.offset});

  final List<T> items;
  final int total;
  final int limit;
  final int offset;

  bool get hasMore => offset + items.length < total;
}

class Task {
  Task({required this.id, required this.name, this.stage, this.project, this.priority = '0'});

  factory Task.fromJson(Map<String, dynamic> json) => Task(
        id: json['id'] as int,
        name: json['name'] as String,
        stage: (json['stage_id'] as Map<String, dynamic>?)?['name'] as String?,
        project: (json['project_id'] as Map<String, dynamic>?)?['name'] as String?,
        priority: json['priority'] as String? ?? '0',
      );

  final int id;
  final String name;
  final String? stage;
  final String? project;
  final String priority;

  bool get isUrgent => priority == '1';
}

/// Minimal client for the `rest_api` Odoo module.
///
/// ```dart
/// final api = OdooApiClient(baseUrl: 'https://my-odoo.com', apiKey: '...');
/// final page = await api.listTasks(projectId: 3);
/// await api.moveTask(page.items.first.id, stageId: 5);
/// ```
class OdooApiClient {
  OdooApiClient({required this.baseUrl, required this.apiKey, http.Client? client})
      : _client = client ?? http.Client();

  final String baseUrl;
  final String apiKey;
  final http.Client _client;

  Map<String, String> get _headers => {
        'Authorization': 'Bearer $apiKey',
        'Content-Type': 'application/json',
      };

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse('$baseUrl/api/v1$path').replace(queryParameters: query);

  Future<Page<Task>> listTasks({int? projectId, String? search, int limit = 20, int offset = 0}) async {
    final query = <String, String>{
      'limit': '$limit',
      'offset': '$offset',
      'order': 'id desc',
      if (projectId != null) 'project_id': '$projectId',
      if (search != null && search.isNotEmpty) 'q': search,
    };
    final body = await _send(() => _client.get(_uri('/tasks', query), headers: _headers));
    final meta = body['meta'] as Map<String, dynamic>;
    return Page(
      items: (body['data'] as List).map((e) => Task.fromJson(e as Map<String, dynamic>)).toList(),
      total: meta['total'] as int,
      limit: meta['limit'] as int,
      offset: meta['offset'] as int,
    );
  }

  Future<Task> createTask({required String name, required int projectId, bool urgent = false}) async {
    final body = await _send(() => _client.post(
          _uri('/tasks'),
          headers: _headers,
          body: jsonEncode({'name': name, 'project_id': projectId, 'priority': urgent ? '1' : '0'}),
        ));
    return Task.fromJson(body['data'] as Map<String, dynamic>);
  }

  Future<Task> moveTask(int taskId, {required int stageId}) async {
    final body = await _send(() => _client.patch(
          _uri('/tasks/$taskId'),
          headers: _headers,
          body: jsonEncode({'stage_id': stageId}),
        ));
    return Task.fromJson(body['data'] as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> _send(Future<http.Response> Function() request) async {
    final response = await request();
    final body = response.body.isEmpty ? <String, dynamic>{} : jsonDecode(response.body) as Map<String, dynamic>;
    if (response.statusCode >= 400) {
      final error = (body['error'] as Map<String, dynamic>?) ?? {};
      throw OdooApiException(
        response.statusCode,
        error['code'] as String? ?? 'unknown',
        error['message'] as String? ?? response.reasonPhrase ?? 'Error',
      );
    }
    return body;
  }

  void close() => _client.close();
}
