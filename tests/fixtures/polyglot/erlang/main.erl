-module(main).
-export([main/1]).

main(_) ->
    io:format("fca erlang ~~w~~n", [sum:add(40, 2)]).
