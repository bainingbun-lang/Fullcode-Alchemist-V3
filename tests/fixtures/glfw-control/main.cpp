#include <GL/glew.h>
#include <GLFW/glfw3.h>
#include <glm/glm.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>
#define STB_IMAGE_IMPLEMENTATION
#include <stb_image.h>
#include <cstdio>

static int presses;
static float x = 400, y = 300;

static const char *vertex = R"(#version 330 core
layout (location = 0) in vec2 position;
uniform mat4 transform;
void main() { gl_Position = transform * vec4(position, 0.0, 1.0); })";
static const char *fragment = R"(#version 330 core
out vec4 color;
uniform vec3 tint;
void main() { color = vec4(tint, 1.0); })";

int main()
{
    if (!glfwInit()) return 1;
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow *window = glfwCreateWindow(800, 600, "control", nullptr, nullptr);
    if (!window) return 1;
    glfwMakeContextCurrent(window);
    glewExperimental = GL_TRUE;
    if (glewInit() != GLEW_OK) return 1;
    glViewport(0, 0, 800, 600);
    glfwSetMouseButtonCallback(window, [](GLFWwindow *w, int, int action, int) {
        if (action != GLFW_PRESS) return;
        double cx, cy;
        glfwGetCursorPos(w, &cx, &cy);
        x = (float)cx;
        y = (float)cy;
        presses++;
        std::printf("click %f %f\n", cx, cy);
    });
    GLuint program = glCreateProgram();
    for (auto [type, source] : {std::pair{GL_VERTEX_SHADER, vertex}, std::pair{GL_FRAGMENT_SHADER, fragment}}) {
        GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint ok = 0;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
        if (!ok) { char text[512]; glGetShaderInfoLog(shader, 512, nullptr, text); std::printf("shader %s\n", text); }
        glAttachShader(program, shader);
    }
    glLinkProgram(program);
    const float quad[] = {-1, -1, 1, -1, -1, 1, 1, 1};
    GLuint array, buffer;
    glGenVertexArrays(1, &array);
    glBindVertexArray(array);
    glGenBuffers(1, &buffer);
    glBindBuffer(GL_ARRAY_BUFFER, buffer);
    glBufferData(GL_ARRAY_BUFFER, sizeof quad, quad, GL_STATIC_DRAW);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, nullptr);
    while (!glfwWindowShouldClose(window)) {
        glClearColor(0.1f, 0.1f, 0.25f, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT);
        glUseProgram(program);
        glm::mat4 transform = glm::ortho(0.0f, 800.0f, 600.0f, 0.0f);
        transform = glm::translate(transform, glm::vec3(x, y, 0));
        transform = glm::scale(transform, glm::vec3(50, 50, 1));
        glUniformMatrix4fv(glGetUniformLocation(program, "transform"), 1, GL_FALSE, glm::value_ptr(transform));
        glUniform3f(glGetUniformLocation(program, "tint"), presses % 2 ? 0.2f : 0.9f, presses % 2 ? 0.8f : 0.5f, 0.2f);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        glfwSwapBuffers(window);
        glfwPollEvents();
    }
    glfwTerminate();
}
